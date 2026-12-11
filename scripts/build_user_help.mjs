// Build-time only: one Markdown source for Sphinx, Lab and the standalone app.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {marked} from '../bridge-frontend/node_modules/marked/lib/marked.esm.js';
const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
for (const [sourceFile, outputFile, title] of [['usage.md','assistant-help.html','SpectroChemPy Assistant user guide'],['whatsnew.md','assistant-whatsnew.html',"What's new · SpectroChemPy Assistant"]]) {
const source=fs.readFileSync(path.join(root,'docs',sourceFile),'utf8').replace(/\r\n/g,'\n');
const digest=crypto.createHash('sha256').update(source).digest('hex');
const logo=fs.readFileSync(path.join(root,'src/scpy_installer/assets/scpy.png')).toString('base64');
const html=`<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<meta name="scpy-help-source-sha256" content="${digest}">
<title>${title}</title>
<style>
:root{color-scheme:light dark;font:16px/1.65 system-ui,sans-serif;color:light-dark(#243544,#e5ebf0);background:light-dark(#fff,#20242a)}
body{max-width:860px;margin:0 auto;padding:28px clamp(18px,5vw,48px) 60px}header{display:flex;align-items:center;gap:12px;padding-bottom:18px;border-bottom:1px solid light-dark(#dce2e7,#414a54)}
header img{width:36px;height:36px}header span{font-weight:600}h1{font-size:1.9rem;line-height:1.25}h2{font-size:1.3rem;line-height:1.4;margin-top:1.8em}a{color:light-dark(#246c98,#87c6ee)}li{margin:6px 0}code{overflow-wrap:anywhere}a:focus-visible{outline:2px solid currentColor;outline-offset:3px}
</style></head><body><header><img src="data:image/png;base64,${logo}" alt="SpectroChemPy"><span>Assistant help · Included with this version</span></header><main>${marked.parse(source)}</main></body></html>\n`;
fs.writeFileSync(path.join(root,'src/scpy_installer/assets',outputFile),html);
}
