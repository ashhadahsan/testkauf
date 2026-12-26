import { useEffect, useRef, type CSSProperties, type ReactNode } from "react";
import { law, parts, type Box, type Rule, type Run, type Shop, type Strip } from "./run.ts";

// The address is #run/view/item, for example #01-1a2b3c4d/agents/F2. So the back button closes what is open.
export const route = () => location.hash.slice(1).split("/");
const show = () => dispatchEvent(new HashChangeEvent("hashchange"));
export const go = (to: string) => { history.pushState(true, "", `#${to}`); show(); };
export const swap = (to: string) => { history.replaceState(history.state, "", `#${to}`); show(); };

/** What an agent says. Its page numbers become links that open the page. */
export function Words({ run, text }: { run: Run; text: string }) {
  const [id, view = "shop"] = route();
  return parts(run, text).map((x, i) => {
    if (typeof x === "string") return x;
    const to = `${id}/${view}/${x.task}-${x.page}`;
    return <a key={i} href={`#${to}`} onClick={(e) => { e.preventDefault(); go(to); }}>{x.words}</a>;
  });
}

export const why = (e: unknown) => (e instanceof Error ? e.message : String(e));
export const day = (at: string) => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "long", year: "numeric" });
export const time = (at: string) => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

/** The colours and the letters of a shop, for its sign. */
export const look = ({ look: l }: Shop) => ({ "--head": l.head, "--onhead": l.onhead, "--act": l.act, "--panel": l.panel, "--back": l.bg, "--type": l.title }) as CSSProperties;
export const Sign = ({ shop }: { shop: Shop }) => <span className="sign" style={look(shop)}>{shop.name}</span>;

const place = ([x, y, w, h]: Box): CSSProperties => ({ left: `${x / 11}%`, top: `${y / 8}%`, width: `${w / 11}%`, height: `${h / 8}%` });
const inside = (b?: Box | null): b is Box => !!b && b[0] < 1100 && b[1] < 800;

/** What the shopper saw. Blue: where it clicked. Pink: the trick. */
export function Shot({ src, alt, hit, marks = [] }: { src: string; alt: string; hit?: Box | null; marks?: Box[] }) {
  return (
    <span className="shot">
      <img src={src} alt={alt} width="1100" height="800" />
      {inside(hit) && <i className="hit" style={place(hit)} />}
      {marks.filter((m) => inside(m)).map((m) => <i key={String(m)} className="mark" style={place(m)} />)}
    </span>
  );
}

/** The place itself, as big as the customer saw it (or as big as a phone allows). In the small picture nobody can read it. */
export function Close({ src, box }: { src: string; box: Box }) {
  const [x, y, w, h] = box, left = Math.max(0, x - 16), top = Math.max(0, y - 12);
  if (!inside(box) || h > 260) return null;
  const width = Math.min(w + 32, 1100 - left), height = Math.min(h + 24, 800 - top), part = (from: number, rest: number) => `${rest ? (from / rest) * 100 : 0}%`;
  return <span className="close-up" role="img" aria-label="The same place, closer"
    style={{ width, aspectRatio: `${width} / ${height}`, backgroundImage: `url("${src}")`, backgroundSize: `${(1100 / width) * 100}% auto`, backgroundPosition: `${part(left, 1100 - width)} ${part(top, 800 - height)}` }} />;
}

/** Two receipts to compare. With the picture, both places are above them as the customer saw them. */
export function Strips({ strips, src }: { strips: Strip[]; src?: string }) {
  const places = !!src && strips.some(([, , box]) => box);
  return (
    <div className={`strips ${places ? "places" : ""}`}>
      {strips.map(([name, rows, box]) => (
        <div className="strip" key={name}><h4>{name}</h4>
          {places && <div>{box && <Close src={src} box={box} />}</div>}
          <div className="paper">{rows.map(([words, value, trick], i) => <div key={i} className={trick ? "proof" : ""}><span>{words}</span><span>{value}</span></div>)}</div>
        </div>
      ))}
      {strips.some(([, rows]) => rows.some(([words]) => words === "Contrast")) && <p>Contrast: 1 is invisible, 21 is black on white. Normal text needs at least 4.5.</p>}
    </div>
  );
}

/** The rule in simple words, and if it is forbidden today. */
export function Law({ rule }: { rule: Rule }) {
  const [now, more] = law(rule);
  return <><p><b>The rule.</b> {rule.plain}.</p><p><b>{now}</b> {more}</p></>;
}

/** A page over the page. Esc, the button and a click next to it close it. */
export function Sheet({ name, id, onClose, children }: { name: string; id: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    if (!d.open) d.showModal();
    d.scrollTop = 0;
    d.querySelector<HTMLElement>("h3")?.focus({ preventScroll: true });
  }, [id]);
  return <dialog ref={ref} aria-label={name} onClose={onClose} onClick={(e) => { if (e.target === e.currentTarget) e.currentTarget.close(); }}>{children}</dialog>;
}
export const CloseButton = () => <button type="button" className="link close" onClick={(e) => e.currentTarget.closest("dialog")!.close()}>Close</button>;
