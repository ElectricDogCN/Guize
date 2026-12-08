import assert from "node:assert/strict";
import test from "node:test";

globalThis.HTMLElement = class {};
const { GuizePlayer, registerGuizePlayer } = await import("../src/player.js");

test("registers the player custom element once", () => {
  const definitions = new Map();
  const registry = {
    get: (name) => definitions.get(name),
    define(name, component) {
      assert.equal(definitions.has(name), false);
      definitions.set(name, component);
    },
  };

  registerGuizePlayer(registry);
  registerGuizePlayer(registry);

  assert.equal(registry.get("guize-player"), GuizePlayer);
});
