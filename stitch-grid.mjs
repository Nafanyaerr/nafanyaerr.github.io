// Origin and pitch in viewport CSS pixels, shared by the artwork and brush.
export function readStitchGrid(anchor) {
  const box = anchor.getBoundingClientRect();
  if (anchor.matches('.hero-goat')) {
    // Both goat players fit the same 32 × 45 viewBox with xMidYMid meet.
    const pitch = Math.min(box.width / 32, box.height / 45);
    return {
      x: box.left + (box.width - 32 * pitch) / 2,
      y: box.top + (box.height - 45 * pitch) / 2,
      pitch
    };
  }
  return {x: box.left, y: box.top, pitch: parseFloat(getComputedStyle(anchor).fontSize)};
}
