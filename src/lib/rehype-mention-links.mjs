// Marks links whose text starts with "@" or "#" (GitHub handles, issue and PR
// numbers) with a `mention` class, so writeups can leave the external-link
// arrow off them.
const textOf = (node) =>
  node.type === "text"
    ? node.value
    : (node.children ?? []).map(textOf).join("");

export default function rehypeMentionLinks() {
  const visit = (node) => {
    if (node.type === "element" && node.tagName === "a") {
      if (/^[@#]/.test(textOf(node).trim())) {
        const props = (node.properties ??= {});
        const classes = props.className ?? [];
        props.className = [
          ...(Array.isArray(classes) ? classes : [classes]),
          "mention",
        ];
      }
    }
    (node.children ?? []).forEach(visit);
  };
  return visit;
}
