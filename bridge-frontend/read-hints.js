// Treat notebook order as a hint only. Never resolve a path on the server,
// evaluate expressions, or infer execution from an assignment.
const literal = /^(?:"([^"\\\r\n]+)"|'([^'\\\r\n]+)')$/;
function pathLiteral(value) {
  const match = literal.exec(value);
  return match && (match[1] || match[2]);
}

// Both the legacy scp.read_omnic(...) and the namespaced
// scp.omnic.read(...) appear in published gallery notebooks.
export function readerCall(expression) {
  return /^scp\.(read(?:_\w+)?|load|[a-zA-Z_]\w*\.read)\s*\(/.exec(expression);
}

export function readHints(notebook) {
  const cells = notebook?.model?.cells;
  const paths = new Map(), hints = [];
  if (!cells) return hints;
  for (let index=0; index<cells.length; index++) {
    const cell = cells.get(index);
    if (cell.type!=='code') continue;
    const source = cell.sharedModel.getSource();
    if (source.length>50000 || /"""|'''|^\s*%%/m.test(source)) {
      paths.clear();
      continue;
    }
    for (const line of source.split('\n')) {
      const assign = /^([a-zA-Z_]\w*)\s*=\s*(.+)$/.exec(line);
      if (!assign) {
        if (line.trim() && !/^\s*(?:#|import |from )/.test(line)) paths.clear();
        continue;
      }
      const [,variable,expression] = assign;
      const call = readerCall(expression);
      if (call) {
        const first = /^\s*("[^"\\]*"|'[^'\\]*'|[a-zA-Z_]\w*)\s*(?:,|\))/.exec(expression.slice(call[0].length));
        const path = first ? pathLiteral(first[1]) || paths.get(first[1]) : undefined;
        hints.push({id:cell.id,index,variable,reader:'scp.'+call[1],path});
      }
      paths.delete(variable);
      const path = pathLiteral(expression.trim());
      if (path) paths.set(variable,path);
    }
  }
  return hints;
}

export function readHint(hints,block) {
  const linked = block.cell_links?.['step-0'] || [];
  if (!linked.length) return hints.length===1 ? hints[0] : undefined;
  for (const id of [...linked].reverse()) {
    const matches = hints.filter(h=>h.id===id);
    if (matches.length) return matches.length===1 ? matches[0] : undefined;
  }
}
