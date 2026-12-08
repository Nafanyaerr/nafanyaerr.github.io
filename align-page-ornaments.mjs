// These SVGs already contain whole cells. Move each ornament as a unit so
// responsive collage positions and mirrored corners share the brush's phase.
const ornaments = Array.from(document.querySelectorAll(
  '.about-ornament--green, .contact-ornament img, .contact-corner'
), element => ({element, dx:0, dy:0}));

function snapOffset(distance, pitch) {
  return Math.round(distance / pitch) * pitch - distance;
}

export function alignPageOrnaments({x, y, pitch}) {
  const positions = ornaments.map(ornament => {
    const bounds = ornament.element.getBoundingClientRect();
    // Measure the original layout position, before our previous translation.
    const dx = snapOffset(bounds.left - ornament.dx - x, pitch);
    const dy = snapOffset(bounds.top - ornament.dy - y, pitch);
    return {ornament, dx, dy};
  });

  for (const {ornament, dx, dy} of positions) {
    if (Math.abs(dx - ornament.dx) < 0.01 && Math.abs(dy - ornament.dy) < 0.01) continue;
    ornament.element.style.translate = `${dx}px ${dy}px`;
    if (ornament.element.matches('.about-ornament--green')) {
      const collage = ornament.element.parentElement;
      collage.style.setProperty('--seam-x', `${dx}px`);
      collage.style.setProperty('--seam-y', `${dy}px`);
    }
    ornament.dx = dx;
    ornament.dy = dy;
  }
}
