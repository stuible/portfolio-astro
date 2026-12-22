import type { Nodes } from "hast";

// Marks links whose text starts with "@" or "#" (GitHub handles, issue and PR
// numbers) with a `mention` class, so writeups can leave the external-link
// arrow off them.
const textOf = (node: Nodes): string =>
  node.type === "text"
    ? node.value
    : "children" in node
      ? node.children.map(textOf).join("")
      : "";

export default function rehypeMentionLinks() {
  const visit = (node: Nodes): void => {
    if (node.type === "element" && node.tagName === "a") {
      if (/^[@#]/.test(textOf(node).trim())) {
        const props = node.properties;
        const classes = props.className ?? [];
        props.className = [
          ...(Array.isArray(classes) ? classes : [String(classes)]),
          "mention",
        ];
      }
    }
    if ("children" in node) node.children.forEach(visit);
  };
  return visit;
}
