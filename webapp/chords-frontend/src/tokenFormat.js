// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// What ChordBuilder keeps beside the chord grammar (webapp/shared/chordTokens.js):
// how each chord plays, and which engine reading belongs to which card.

import { BARE, blocksToKeys, parseToken, serializeToken, splitTopLevel } from "@shared/chordTokens.js";

// The chord cards in order, in and out of groups.
const chordsOf = (blocks) =>
  blocks.flatMap((b) => (b.kind === "group" ? b.chords : [b])).filter((b) => b.kind === "chord");

// The blocks that are some text: an emptied group is none, and isn't sent.
const sent = (blocks) => blocks.filter(serializeToken);

/** The chart the cards make. */
export const sentKeys = (blocks) => blocksToKeys(sent(blocks));

// How each chord plays (Strike/Sustain/Arp) isn't part of the token grammar, so
// a progression keeps it next to its keys: one mode per chord card, in order.
export const blocksToModes = (blocks) => chordsOf(blocks).map((c) => c.mode);

export function toBlocks(keys, modes = []) {
  const blocks = splitTopLevel(keys).map(parseToken);
  chordsOf(blocks).forEach((c, i) => {
    // Every card has a quality: a bare root is the plain triad here.
    if (c.recipe === BARE) c.recipe = "maj";
    c.mode = modes[i] || "strike";
  });
  return blocks;
}

// What the engine made of each block and each chord in a group, by block id.
export function segmentsById(blocks, segments) {
  return new Map(
    sent(blocks).flatMap((b, i) => [
      [b.id, segments[i]],
      ...(b.kind === "group" ? b.chords.map((c, j) => [c.id, segments[i].chords[j]]) : []),
    ])
  );
}
