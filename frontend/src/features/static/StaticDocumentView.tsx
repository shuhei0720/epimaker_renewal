import { Link } from "react-router";
import type { Block, StaticDocument } from "./content/types.ts";

function BlockView({ block }: { block: Block }) {
  switch (block.type) {
    case "paragraph":
      return <p className="leading-relaxed whitespace-pre-line text-slate-700">{block.text}</p>;
    case "subheading":
      return <h3 className="pt-2 text-base font-bold text-slate-900">{block.text}</h3>;
    case "list": {
      const List = block.ordered ? "ol" : "ul";
      return (
        <List className={`space-y-1 pl-6 text-slate-700 ${block.ordered ? "list-decimal" : "list-disc"}`}>
          {block.items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </List>
      );
    }
    case "image":
      return (
        <img
          src={block.src}
          alt={block.alt}
          loading="lazy"
          className="max-h-[600px] max-w-full rounded-lg border border-slate-200"
        />
      );
    case "link":
      return (
        <p>
          <Link to={block.to} className="link">
            {block.text}
          </Link>
        </p>
      );
  }
}

function Blocks({ blocks }: { blocks: Block[] }) {
  return (
    <div className="space-y-3">
      {blocks.map((block, index) => (
        <BlockView key={index} block={block} />
      ))}
    </div>
  );
}

// 静的ページの本文。節の見出しを押すと開閉できる（UI-04・UI-05）
export function StaticDocumentView({
  document,
  defaultOpen,
}: {
  document: StaticDocument;
  defaultOpen: boolean;
}) {
  return (
    <div className="space-y-4">
      {document.lead.length > 0 ? <Blocks blocks={document.lead} /> : null}
      {document.sections.map((section) => (
        <details
          key={section.heading}
          open={defaultOpen}
          className="group rounded-xl border border-slate-200 bg-white open:shadow-xs"
        >
          <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-4 py-3 font-bold text-slate-900 [&::-webkit-details-marker]:hidden">
            <h2 className="text-base sm:text-lg">{section.heading}</h2>
            <span aria-hidden="true" className="text-slate-400 transition group-open:rotate-180">
              ▾
            </span>
          </summary>
          <div className="border-t border-slate-100 px-4 py-4">
            <Blocks blocks={section.blocks} />
          </div>
        </details>
      ))}
      {document.closing.length > 0 ? <Blocks blocks={document.closing} /> : null}
    </div>
  );
}
