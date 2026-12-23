// Geometry adapted from Draftmancer (MIT © 2020 Yoann Maret-Verdant), see LICENSE.
// Senryoku/Draftmancer@d11708ad5adbef3117c5a053e114796e08725e21
// client/src/helper.ts:215–228, onEnterBoosterCards.
// Jing Stack uses untransformed layout slots in one coordinate space, normalizes
// uniform or per-axis CSS scaling, and centers even/odd fans symmetrically.
export function pileOrigin(parent, slot, index, count, scaleX = 1, scaleY = 1) {
  if (![parent, slot].every((box) => box && [box.left, box.top, box.width, box.height].every(Number.isFinite))
      || ![scaleX, scaleY].every((value) => Number.isFinite(value) && value > 0)
      || !Number.isInteger(index) || !Number.isInteger(count) || index < 0 || index >= count) {
    throw new RangeError('Invalid card position.');
  }
  const target = [parent.left + parent.width / 2, parent.top + parent.height / 2];
  const center = [slot.left + slot.width / 2, slot.top + slot.height / 2];
  return {
    x: (target[0] - center[0]) / scaleX,
    y: (target[1] - center[1]) / scaleY,
    angle: index - (count - 1) / 2,
  };
}

// Local demo contract. The original service does not establish exactly-once delivery.
// One fixed receipt at a time. Replaying or skipping the presentation never mutates it.
export function acceptOnce(previous, ids, spotlight) {
  if (previous) return previous;
  if (!Array.isArray(ids) || !ids.length || !ids.every(id => typeof id === 'string' && id.length)) {
    throw new TypeError('Expected the awarded card IDs.');
  }
  const owned = Object.freeze([...ids]);
  return Object.freeze({ owned, visible: Object.freeze(owned.filter(spotlight)) });
}
