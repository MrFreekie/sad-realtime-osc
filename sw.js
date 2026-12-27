// Service worker for the site root, so the short address (without web/)
// opens the app offline too. web/sw.js can't do it: a service worker only
// covers its own folder and below, and GitHub Pages can't widen that.
//
// The root page only redirects to web/, so this answers it with that
// redirect directly and caches nothing. web/sw.js handles the rest.
// Registered by web/js/app.js.

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  const root = new URL("./", self.location);
  if (event.request.mode !== "navigate") return;
  if (url.pathname !== root.pathname && url.pathname !== `${root.pathname}index.html`) return;
  event.respondWith(Response.redirect(new URL(`web/${url.search}`, root)));
});
