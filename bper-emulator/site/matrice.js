/* V09 24:00. A single text-only Excel sheet, also available in the offline simulator.
   Use inline strings so operator input is never interpreted as an Excel formula. */
(() => {
  "use strict";
  const encode = s => new TextEncoder().encode(s);
  function zip(files) {
    // ZIP method 0 (stored), DOS date 1980-01-01. No library or external service.
    const local = [], central = [];
    let offset = 0, size = 0;
    for (const [path, xml] of Object.entries(files)) {
      const name = encode(path), body = encode(xml);
      let crc = -1;
      for (const byte of body) {
        crc ^= byte;
        for (let b = 0; b < 8; b++) crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
      }
      const header = new DataView(new ArrayBuffer(30));
      header.setUint32(0, 0x04034b50, true);
      header.setUint16(4, 20, true);
      header.setUint16(12, 33, true);
      header.setUint32(14, ~crc, true);
      header.setUint32(18, body.length, true);
      header.setUint32(22, body.length, true);
      header.setUint16(26, name.length, true);
      local.push(header, name, body);
      const entry = new DataView(new ArrayBuffer(46));
      entry.setUint32(0, 0x02014b50, true);
      entry.setUint16(4, 20, true);
      new Uint8Array(entry.buffer, 6, 26).set(new Uint8Array(header.buffer, 4));
      entry.setUint32(42, offset, true);
      central.push(entry, name);
      offset += 30 + name.length + body.length;
      size += 46 + name.length;
    }
    const end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true);
    for (const i of [8, 10]) end.setUint16(i, central.length / 2, true);
    end.setUint32(12, size, true);
    end.setUint32(16, offset, true);
    return new Blob([...local, ...central, end], {type:"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"});
  }
  window.checklistWorkbook = rows => {
    const ns = "http://schemas.openxmlformats.org/";
    const main = ns+"spreadsheetml/2006/main";
    const rel = ns+"officeDocument/2006/relationships";
    const type = "application/vnd.openxmlformats-officedocument.spreadsheetml.";
    const relation = (kind, path) => `<Relationships xmlns="${ns}package/2006/relationships"><Relationship Id="rId1" Type="${rel}/${kind}" Target="${path}"/></Relationships>`;
    const text = s => s.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g,"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
    const data = rows.map(r => "<row>"+r.map(s => `<c t="inlineStr"><is><t xml:space="preserve">${text(s)}</t></is></c>`).join("")+"</row>").join("");
    return zip({
      "[Content_Types].xml":`<Types xmlns="${ns}package/2006/content-types">
        <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
        <Override PartName="/xl/workbook.xml" ContentType="${type}sheet.main+xml"/>
        <Override PartName="/xl/worksheets/sheet1.xml" ContentType="${type}worksheet+xml"/></Types>`,
      "_rels/.rels":relation("officeDocument","xl/workbook.xml"),
      "xl/workbook.xml":`<workbook xmlns="${main}" xmlns:r="${rel}"><sheets><sheet name="Matrice Dati Checklist" sheetId="1" r:id="rId1"/></sheets></workbook>`,
      "xl/_rels/workbook.xml.rels":relation("worksheet","worksheets/sheet1.xml"),
      "xl/worksheets/sheet1.xml":`<worksheet xmlns="${main}"><cols><col min="1" max="2" width="38" customWidth="1"/></cols><sheetData>${data}</sheetData></worksheet>`,
    });
  };
})();
