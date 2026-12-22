// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// ChordBuilder was an installable app, and its service worker kept a copy of it.
// Browsers that installed it look here for a new version of that worker. This one
// removes itself and what the old one kept, and reloads any open ChordBuilder
// page, which then comes to index.html beside it and goes on to the instrument.
// It leaves alone what the rest of the site keeps (the instrument's SoundFonts).
self.addEventListener("install", () => self.skipWaiting());

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const scope = self.registration.scope;
    for (const name of await caches.keys()) {
      if ((name.startsWith("workbox-") && name.endsWith(scope)) || name === "chords-catalogue") {
        await caches.delete(name);
      }
    }
    await self.registration.unregister();
    for (const client of await self.clients.matchAll({ type: "window" })) client.navigate(client.url);
  })());
});
