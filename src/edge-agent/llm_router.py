from __future__ import annotations

"""
llm_router.py

Router di pagina ed estrazione campi basato su:
 - MLPageRouter: uses the offline DINOv3 page classifier
 - LLMPageRouter: usa OpenAI Vision per routing + estrazione

Nota: L'LLMPageRouter è implementato in modo resiliente: se manca API key o
fallisce la chiamata, ritorna (None, 0.0, {}).
"""

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from PIL import Image

MIN_PAGE_CONFIDENCE = 0.60
REMOTE_DISABLED_REASON = "Modalità remota disabilitata: l'Edge Agent elabora solo offline."
OpenAI = None  # type: ignore  # Remote router SDK disabled in offline-only mode.


@dataclass
class RouterResult:
    page_type: Optional[str]
    confidence: float
    fields: Dict[str, Any]
    # opzionali: per spiegare mismatch/diagnostica
    reason: Optional[str] = None
    expected: Optional[str] = None
    margin: Optional[float] = None
    runner_up: Optional[str] = None


class PageRouter:
    def route(self, image: Image.Image) -> RouterResult:
        raise NotImplementedError

    def locate_window(self, image: Image.Image, *, within_os_window: bool = False) -> Optional[Any]:
        return None


def classification_to_router_result(res: Any) -> RouterResult:
    """Convert a full local Classification verdict into a RouterResult."""
    return RouterResult(
        page_type=res.label,
        confidence=float(res.score or 0.0),
        fields={},
        reason=getattr(res, "rejected_by", None),
        margin=getattr(res, "margin", None),
        runner_up=getattr(res, "runner_up", None),
    )


class MLPageRouter(PageRouter):
    """Owns the local classifier used by the capture worker."""

    def __init__(
        self,
        templates_dir: Path,
        classifier: Optional[Any] = None,
        *,
        min_reject_margin: Optional[float] = None,
    ) -> None:
        from dinov3_router import DINOv3PageClassifier

        self.classifier = classifier if classifier is not None else DINOv3PageClassifier(
            templates_dir, min_reject_margin=max(0.0, float(min_reject_margin or 0.0)),
        )

    def route(self, image: Image.Image) -> RouterResult:
        classify_detailed = getattr(self.classifier, "classify_detailed", None)
        if callable(classify_detailed):
            return classification_to_router_result(classify_detailed(image))
        label, score = self.classifier.classify(image)
        return RouterResult(page_type=label, confidence=float(score or 0.0), fields={})

    def route_aligned(self, image: Image.Image, clipped_sides: tuple[str, ...]) -> RouterResult:
        classify_aligned = getattr(self.classifier, "classify_detailed_aligned", None)
        if clipped_sides and callable(classify_aligned):
            return classification_to_router_result(classify_aligned(image, clipped_sides))
        return self.route(image)

    def locate_window(self, image: Image.Image, *, within_os_window: bool = False) -> Optional[Any]:
        locate = getattr(self.classifier, "locate_window", None)
        if not callable(locate):
            return None
        return locate(image, within_os_window=within_os_window)

    def recognize_screen(self, image: Image.Image) -> Optional[Any]:
        """What the whole frame shows by its nearest examples (ADR 0067); None when the classifier has none."""
        recognize = getattr(self.classifier, "recognize_screen", None)
        return recognize(image) if callable(recognize) else None

    def observe_screen(self, image: Image.Image) -> Tuple[Optional[Any], Optional[Any]]:
        """What the whole frame shows by its examples and by the trained head, from one forward (ADR 0067, 0070)."""
        observe = getattr(self.classifier, "observe_screen", None)
        return observe(image) if callable(observe) else (None, None)

    def reads_screen_head(self) -> Optional[bool]:
        """Whether the classifier's screen head decides the captures (ADR 0071); None for a classifier without one."""
        reads = getattr(self.classifier, "reads_screen_head", None)
        return reads() if callable(reads) else None

    def verify_window(self, image: Image.Image) -> Optional[Any]:
        classify = getattr(self.classifier, "classify_detailed", None)
        if not callable(classify):
            return None
        return classify(image)


class LLMPageRouter(PageRouter):
    """
    Router LLM (OpenAI Vision). Legge un file prompts.json con definizione delle pagine
    e dei campi da estrarre e costruisce un prompt strutturato con richiesta
    di output JSON.
    """

    def __init__(
            self,
            prompts_path: Path,
            *,
            provider: str = "openai",
            base_url: str = "https://api.openai.com/v1",
            model: str = "gpt-4o-mini",
            api_key: str = "",
            timeout: int = 60,
    ) -> None:
        self.prompts_path = Path(prompts_path)
        self.provider = provider
        self.base_url = base_url
        self.model = model
        self.api_key = api_key or ""
        self.timeout = int(timeout)
        self._spec: Dict[str, Any] = {}
        self._load_spec()
        self._load_prompt_templates()

        # Modalità remota disabilitata: nessun client esterno viene mai inizializzato.
        self._client = None
        self._last_debug: Dict[str, Any] = {}
        self._expected_page: Optional[str] = None

    def _load_spec(self) -> None:
        try:
            if self.prompts_path.exists():
                self._spec = json.loads(self.prompts_path.read_text(encoding="utf-8"))
            else:
                self._spec = {"pages": [], "fields": {}}
        except Exception:  # noqa: BLE001
            self._spec = {"pages": [], "fields": {}}

    def _load_prompt_templates(self) -> None:
        """
        Carica i template del router dal catalogo prompts/.

        L'import resta dentro il costruttore, non a livello di modulo: così un
        catalogo illeggibile solleva qui dentro, dove _init_router() del capture
        worker lo cattura e disabilita il solo router, invece di far fallire
        l'import di questo modulo (che avviene lungo la catena ui.main_window e
        porterebbe giù l'intera app).
        """
        # prompt_store sta nella root del repo: stessa convenzione di
        # local_extraction_client.py, così il modulo non dipende dall'ordine
        # con cui altri moduli hanno sistemato sys.path.
        import app_paths  # type: ignore

        root = str(app_paths.src_dir())
        if not app_paths.is_frozen() and root not in sys.path:
            sys.path.insert(0, root)

        from prompt_store import get_part

        self._tpl_system = get_part("page_router_system", "base")
        self._tpl_system_expected = get_part("page_router_system", "expected_page")
        self._tpl_user_header = get_part("page_router_user", "header")
        self._tpl_user_expected = get_part("page_router_user", "expected_page")
        self._tpl_user_page_line = get_part("page_router_user", "page_line")
        self._tpl_user_footer = get_part("page_router_user", "footer")

    def _build_system_prompt(self) -> str:
        pages = [p.get("name") for p in self._spec.get("pages", []) if p.get("name")]
        expected_txt = (
            self._tpl_system_expected.format(expected_page=self._expected_page)
            if self._expected_page else ""
        )
        return self._tpl_system.format(pages=", ".join(pages)) + expected_txt

    def _build_user_prompt(self) -> str:
        lines = [self._tpl_user_header]
        if self._expected_page:
            lines.append(self._tpl_user_expected.format(expected_page=self._expected_page))
        for p in self._spec.get("pages", []):
            name = p.get("name", "")
            hints = p.get("hints", "")
            lines.append(self._tpl_user_page_line.format(name=name, hints=hints))
        lines.append(self._tpl_user_footer)
        return "\n".join(lines)

    def set_expected_page(self, name: Optional[str]) -> None:
        """Suggerisce al router qual è la prossima pagina attesa per aumentare la precisione."""
        self._expected_page = name

    def get_page_hints(self, name: str) -> Optional[str]:
        """Ritorna gli hints per una pagina dal file prompts.json, se presenti."""
        try:
            for p in self._spec.get("pages", []):
                if p.get("name") == name:
                    return p.get("hints")
        except Exception:
            pass
        return None

    def _read_decision(self, data: Dict[str, Any]) -> RouterResult:
        """Abstain when the provider cannot support its proposed page."""
        pages = self._spec.get("pages", [])
        catchall = next((p["name"] for p in pages if p.get("catchall")), None)
        label = str(data.get("page_type", "")).strip().casefold()
        page = next((p for p in pages if label and p.get("name", "").casefold() == label), None)
        raw_score = data.get("confidence")
        try:
            score = 0.0 if isinstance(raw_score, bool) else float(raw_score)
        except (TypeError, ValueError, OverflowError):
            score = 0.0
        if page is None or not MIN_PAGE_CONFIDENCE <= score <= 1.0:
            return RouterResult(catchall, 0.0, {}, reason="Pagina incerta.", expected=self._expected_page)

        allowed = page.get("evidence_texts")
        if allowed is not None:
            def words(value: str) -> list[str]:
                return re.findall(r"[^\W_]+", value.casefold())

            evidence = data.get("evidence")
            if not isinstance(evidence, str) or not any(words(evidence) == words(text) for text in allowed):
                return RouterResult(catchall, 0.0, {}, reason="Riscontro visivo insufficiente.", expected=self._expected_page)

        return RouterResult(page["name"], score, {}, reason=data.get("reason"), expected=self._expected_page)

    def route(self, image: Image.Image) -> RouterResult:
        """Modalità remota disabilitata: non effettua mai chiamate di rete."""
        _ = image
        self._last_debug = {"error": REMOTE_DISABLED_REASON}
        return RouterResult(
            None,
            0.0,
            {},
            reason=REMOTE_DISABLED_REASON,
            expected=self._expected_page,
        )

    def get_last_debug(self) -> Dict[str, Any]:
        """Ritorna i dettagli dell'ultimo scambio (prompt/risposta/parsed)."""
        return dict(self._last_debug)
