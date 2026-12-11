// Electron work-area coordinates are already scaled device-independent pixels.
function windowGeometry(area, saved) {
  const minWidth = Math.min(720, area.width);
  const minHeight = Math.min(600, area.height);
  const valid = saved && ['x', 'y', 'width', 'height'].every(key => Number.isInteger(saved[key])) && saved.width > 0 && saved.height > 0;
  const width = Math.min(area.width, Math.max(minWidth, Math.round(valid ? saved.width : area.width * .8)));
  const height = Math.min(area.height, Math.max(minHeight, Math.round(valid ? saved.height : area.height * .8)));
  const x = valid ? saved.x : area.x + (area.width - width) / 2;
  const y = valid ? saved.y : area.y + (area.height - height) / 2;
  return {
    width, height, minWidth, minHeight,
    x: Math.round(Math.max(area.x, Math.min(x, area.x + area.width - width))),
    y: Math.round(Math.max(area.y, Math.min(y, area.y + area.height - height))),
  };
}
module.exports = { windowGeometry };
