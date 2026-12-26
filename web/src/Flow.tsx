// The agents: who worked, in which order, and where a claim went back and forth. The lines are drawn between the real places of the boxes,
// so the same page works from left to right on a big screen and from top to bottom on a phone.
import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { SHOPPERS, TASKS, colour, holds, lines, many, open, sorted, standing, title, word, type Run, type Side } from "./run.ts";

type State = "idle" | "busy" | "done";
type Edge = [from: string, to: string, state: State];
type Point = { top: boolean; word: string; kind: Side | "busy" };

/** Each turn of the argument. The Detective plays on the upper line, the Defender on the lower one. */
function turns(run: Run, id: string): Point[] {
  const f = run.findings[id]!;
  const out: Point[] = [{ top: true, word: "a trick", kind: "trick" }];
  for (const t of [...f.talk, ...(run.live[id] ?? [])]) {
    const [said, kind] = word(t);
    out.push({ top: t.by === "detective" || t.by === "person", word: t.by === "person" ? "you" : said, kind });
  }
  if (run.said[id]?.say === "again" && !run.live[id]) out.push({ top: true, word: "you", kind: "you" });
  if (run.working[`defender ${id}`]) out.push({ top: false, word: "thinks", kind: "busy" });
  if (run.working[`detective ${id}`]) out.push({ top: true, word: "thinks", kind: "busy" });
  return out;
}

function Argument({ run, id }: { run: Run; id: string }) {
  const f = run.findings[id]!, all = turns(run, id).slice(-10); // more does not fit on a phone, and the window with the finding shows everything
  let end = 0;
  const at = all.map((p) => (end += p.kind === "you" ? 1.5 : 1) - 0.5), slots = Math.max(end, 5);
  const x = (i: number) => `${(at[i]! / slots) * 100}%`, y = (p: Point) => (p.top ? 24 : 52);
  const upper = f.by === "code" ? "Counting" : "Detective", lower = f.talk.at(-1)?.by === "code" ? "Proof" : "Defender";
  return (
    <div className="argument" role="img" aria-label={all.map((p) => (p.kind === "you" ? "You: look again" : `${p.top ? upper : lower}: ${p.word}`)).join(", then ")}>
      <div className="rails"><span>{upper}</span><span>{lower}</span></div>
      <svg height="76" width="100%">
        <line x1="0" x2="100%" y1="24" y2="24" className="rail" /><line x1="0" x2="100%" y1="52" y2="52" className="rail" />
        {all.slice(1).map((p, i) => <line key={i} x1={x(i)} y1={y(all[i]!)} x2={x(i + 1)} y2={y(p)} className={`way ${p.kind}`} />)}
        {all.map((p, i) => <g key={i} className={p.kind}><circle cx={x(i)} cy={y(p)} r="6" /><text x={x(i)} y={p.top ? 12 : 72} textAnchor="middle">{p.word}</text></g>)}
      </svg>
    </div>
  );
}

const PARTS = ["measure", "reader", "detective", "you", "fixer"] as const;
type Part = (typeof PARTS)[number];

function About({ run, part }: { run: Run; part: Part }) {
  const all = Object.values(run.findings), coded = all.filter((f) => f.by === "code").length, fixes = all.filter((f) => f.fix).length, pages = Object.keys(run.sheets).length;
  const took = (who: string) => Object.entries(run.seconds).filter(([k]) => k.split(" ")[0] === who).reduce((n, [, s]) => n + s, 0);
  const made = (who: string, model: string) => took(who) > 0 && <p className="soft">{model}, {many(Math.round(took(who)), "second")} of work</p>;
  const text: Record<Part, [string, ReactNode]> = {
    measure: ["Counting", <><p>Plain code, no AI. It counts clicks, compares the first price with the last one, waits until a time limit is over, and compares the numbers in the shop with the true ones. The owner of the shop gave us a list of those.</p>
      {run.measured && <ul className="checks">{run.measured.map((m, i) => <li key={i} className={m.verdict}><b>{run.rules[m.rule]?.name}</b> {m.says}</li>)}</ul>}</>],
    reader: ["Second reader", <>{made("reader", `AI model ${run.worker}`)}<p>It sees only the sentences next to the tick boxes and nothing else of the shop. If a sentence confuses it, it confuses a customer too.</p></>],
    detective: ["Detective", <>{made("detective", `AI model ${run.worker}`)}<p>It gets {pages ? `${many(pages, "different page")}, each` : "every page"} as text and as a picture, and the ten rules that need judgement. The other five are counted without AI. For each trick it must copy the shop's own words. Then the program looks for these words on the page. If they are not there, the Detective gets one more try.</p>
      {!!all.length && <p>It named {many(all.length - coded, "possible trick")}.{!!coded && ` ${coded} more ${coded === 1 ? "comes" : "come"} from counting.`}</p>}
      {made("defender", `Defender: AI model ${run.other}`)}<p>The Defender speaks for the shop and uses another AI model. It looks for a good reason for each one, for two rounds at most.</p></>],
    you: ["You", <p>Nothing is a trick before you say so. The test is saved and waits for you, for days if you like. If you send something back with a note, both agents look again. You can change every answer later.</p>],
    fixer: ["Fixer", <>{made("fixer", `AI model ${run.worker}`)}<p>For each trick that you agreed to, it writes how the shop can do the same thing in a fair way. The program marks every price in it that is nowhere in the shop.</p>{!!fixes && <p>It wrote {many(fixes, "fair version")}. You find them in the report.</p>}</>],
  };
  return <section className="about" aria-live="polite"><h3>{text[part][0]}</h3>{text[part][1]}</section>;
}

export function Flow({ run, onOpen }: { run: Run; onOpen: (item: string) => void }) {
  const root = useRef<HTMLDivElement>(null);
  const [paths, setPaths] = useState<[string, State][]>([]), [part, setPart] = useState<Part>("detective");
  const ids = sorted(run), coded = ids.filter((i) => run.findings[i]!.by === "code").length, waiting = open(run).length, fixing = Object.keys(run.working).some((k) => k.startsWith("fixer"));
  const back = run.measured !== null || ids.length > 0;
  const did = (who: string): State => (run.working[who] ? "busy" : run.seconds[who] !== undefined ? "done" : "idle");
  const states: Record<Part, State> = {
    measure: did("measure"), reader: did("reader"), detective: ids.length ? "done" : did("detective"),
    you: waiting ? "busy" : ids.some((i) => run.findings[i]!.person || run.said[i]) ? "done" : "idle",
    fixer: fixing ? "busy" : ids.some((i) => run.findings[i]!.fix) ? "done" : "idle",
  };

  useLayoutEffect(() => {
    const el = root.current!;
    const walked = (t: (typeof TASKS)[number]): State => (run.walks[t]?.ended ? "done" : run.walks[t] ? "busy" : "idle");
    const single: Edge[] = [
      ...TASKS.map((t): Edge => [t, "bus", walked(t)]), ["bus", "measure", states.measure], ["bus", "reader", states.reader], ["measure", "detective", states.detective], ["reader", "detective", states.reader === "idle" ? "idle" : states.detective],
      ...ids.map((i): Edge => [run.findings[i]!.by === "code" ? "measure" : "detective", i, "done"]),
      ...ids.filter((i) => run.findings[i]!.status !== "dropped").map((i): Edge => [i, "you", run.findings[i]!.person || run.said[i] ? "done" : holds(run.findings[i]!) ? "busy" : "idle"]),
      ["you", "fixer", states.fixer],
    ];
    const shopping: State = back ? "done" : "busy";
    const grouped: Edge[] = [["shoppers", "checks", shopping], ["checks", "detective", states.detective], ["detective", "strips", ids.length ? "done" : "idle"], ["strips", "you", states.you], ["you", "fixer", states.fixer]];
    const draw = () => {
      const base = el.getBoundingClientRect(), tall = getComputedStyle(el).getPropertyValue("--tall") === "1";
      const at = (n: string) => el.querySelector(`[data-n="${n}"]`)!.getBoundingClientRect();
      setPaths((tall ? grouped : single).map(([a, b, state]) => {
        const p = at(a), q = at(b);
        const [x1, y1, x2, y2] = tall ? [p.left + p.width / 2, p.bottom, q.left + q.width / 2, q.top] : [p.right, p.top + p.height / 2, q.left, q.top + q.height / 2];
        const [a1, b1, a2, b2] = [x1 - base.left, y1 - base.top, x2 - base.left, y2 - base.top].map(Math.round) as [number, number, number, number];
        return [tall ? `M${a1} ${b1}C${a1} ${(b1 + b2) / 2} ${a2} ${(b1 + b2) / 2} ${a2} ${b2}` : `M${a1} ${b1}C${(a1 + a2) / 2} ${b1} ${(a1 + a2) / 2} ${b2} ${a2} ${b2}`, state];
      }));
    };
    draw();
    const watch = new ResizeObserver(draw);
    watch.observe(el);
    return () => watch.disconnect();
  }, [run]);

  const node = (n: Part, name: string, small: string) => (
    <button type="button" data-n={n} className={`node ${states[n]}`} aria-pressed={part === n} onClick={() => setPart(n)}><b>{name}</b><span>{small}</span></button>
  );
  const seconds = (who: Part) => (states[who] === "busy" ? "at work" : run.seconds[who] !== undefined ? many(Math.round(run.seconds[who]), "second") : "");
  return (
    <div className="agents">
      <div className="flow" ref={root}>
        <svg className="lines" aria-hidden="true">{paths.map(([d, state], i) => <path key={i} d={d} className={state} />)}</svg>
        <section><h2>Six shoppers</h2><div className="shoppers" data-n="shoppers">{TASKS.map((t) => {
          const w = run.walks[t], all = w ? lines(t, w) : [];
          return <button key={t} type="button" data-n={t} className={`node ${w?.ended ? "done" : w ? "busy" : "idle"}`} disabled={!w} aria-haspopup="dialog" onClick={() => onOpen(`${t}-0`)}>
            <b>{SHOPPERS[t].name}</b><span>{!w ? (back ? "not possible" : "waits") : w.ended && w.ended !== "done" ? all.at(-1)!.words : many(all.reduce((sum, l) => sum + l.count, 0), "click")}</span></button>;
        })}</div></section>
        <i className="bus" data-n="bus" />
        <section><h2>Two checks</h2><div className="checks-col" data-n="checks">{node("measure", "Counting", states.measure === "busy" ? "at work" : coded ? many(coded, "possible trick") : "no AI")}{node("reader", "Second reader", seconds("reader") || (back && states.detective !== "idle" ? "nothing to read" : ""))}</div></section>
        <section><h2>One detective</h2>{node("detective", "Detective", ids.length ? many(ids.length - coded, "possible trick") : seconds("detective"))}</section>
        <section className="strips-col"><h2>The argument about each possible trick, from left to right</h2><div className="claims" data-n="strips">
          {!ids.length && <p className="claim none">{run.state === "finished" ? "Nothing looked like a trick." : "Everything that looks like a trick comes here, and two agents argue about it."}</p>}
          {ids.map((i) => (
            <button key={i} type="button" data-n={i} className={`claim ${colour(run, i)}`} aria-haspopup="dialog" onClick={() => onOpen(i)}>
              <span className="claim-head"><b>{title(run, run.findings[i]!)}</b><span>{standing(run, i)}</span></span>
              <Argument run={run} id={i} />
            </button>
          ))}
        </div></section>
        <section><h2>Your decision</h2>{node("you", "You", waiting ? `${waiting} open` : states.you === "done" ? "all answered" : "")}</section>
        <section><h2>Fair versions</h2>{node("fixer", "Fixer", fixing ? "at work" : states.fixer === "done" ? many(ids.filter((i) => run.findings[i]!.fix).length, "fair version") : "")}</section>
      </div>
      <About run={run} part={part} />
    </div>
  );
}
