// The ⌥-keys, turned into commands for the app.

// By physical key, since ⌥ changes the character a key types on a Mac.
const KEY_COMMANDS = new Map<string, Command>([
  ["Space", { cmd: "toggle" }],
  ["ArrowRight", { cmd: "next" }],
  ["ArrowLeft", { cmd: "prev" }],
  ["ArrowDown", { cmd: "nextPara" }],
  ["ArrowUp", { cmd: "prevPara" }],
  ["Equal", { cmd: "speed", delta: 0.05 }],
  ["Minus", { cmd: "speed", delta: -0.05 }],
]);
// Where the ⌥-keys keep their usual meaning, such as moving by word.
const TEXT_FIELDS = "input, textarea, select";

function inTextField(event: KeyboardEvent): boolean {
  // The element the key went to, even inside a shadow root.
  const target = event.composedPath()[0];
  return (
    target instanceof HTMLElement &&
    (target.isContentEditable || target.closest(TEXT_FIELDS) !== null)
  );
}

/** Gives the command for each ⌥-key pressed, unless another modifier is held, the key is
 * repeating, or it was typed into a text field. Safari's own action for the key is
 * prevented; the page's listeners still see it. Answers a function that stops listening. */
export function listenForKeys(give: (command: Command) => void): () => void {
  function onKeyDown(event: KeyboardEvent): void {
    if (!event.altKey || event.metaKey || event.ctrlKey || event.shiftKey || event.repeat) return;
    const command = KEY_COMMANDS.get(event.code);
    if (command === undefined || inTextField(event)) return;
    event.preventDefault();
    give(command);
  }
  document.addEventListener("keydown", onKeyDown, true);
  return () => document.removeEventListener("keydown", onKeyDown, true);
}
