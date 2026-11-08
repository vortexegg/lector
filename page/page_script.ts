// The page script Lector injects into the Safari tab it reads. Running it
// defines `window.__lector`; its completion value tells the caller it loaded.

interface LectorPage {
  readonly version: string;
}

(window as Window & { __lector?: LectorPage }).__lector = { version: "0.1.0" };

("ok");
