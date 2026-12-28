// One finding, big enough to understand it: the pictures and numbers on the left, the rule, the argument and your answer on the right.
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Close, CloseButton, Law, Sheet, Shot, Strips, Words, why } from "./parts.tsx";
import { HOW, SHOPPERS, lines, many, nth, open, title, word, type Box, type Run, type Say, type Task, type Turn, type Walk } from "./run.ts";

type Slide = { src: string; words: string; hit: Box | null; marks: Box[] };

function Slides({ slides, start = 0, children }: { slides: Slide[]; start?: number; children: (at: number) => ReactNode }) {
  const [want, setAt] = useState(start), at = Math.min(want, slides.length - 1); // an address can open a page that is still on its way
  const s = slides[at];
  if (!s) return null;
  return (
    <>
      <a className="big" href={s.src} target="_blank" rel="noreferrer" aria-label="Open this picture alone"><Shot src={s.src} alt="What the shopper saw" hit={s.marks.length ? null : s.hit} marks={s.marks} /></a>
      <div className="steps">
        <span aria-live="polite">{s.words}</span>
        {slides.length > 1 && <div><button type="button" disabled={at === 0} onClick={() => setAt(at - 1)}>Back</button><button type="button" disabled={at === slides.length - 1} onClick={() => setAt(at + 1)}>Next</button></div>}
      </div>
      {children(at)}
    </>
  );
}

const count = ({ pages }: Walk, i: number) => `Page ${i + 1} of ${pages.length}${pages[i]?.name ? `, “${pages[i].name}”` : ""}`;

/** Everything that one shopper saw, page by page. */
export function WalkSheet({ run, files, task, start, onClose }: { run: Run; files: string; task: Task; start: number; onClose: () => void }) {
  const walk = run.walks[task]!, all = lines(task, walk), { name, told } = SHOPPERS[task];
  const slides = walk.pages.map((p, i) => {
    const l = all[i];
    return { src: files + p.picture, hit: l?.at ?? null, marks: [], words: `${count(walk, i)}${l ? `: ${l.count ? `clicks “${l.words}”` : l.words.toLowerCase()}` : ""}` };
  });
  return (
    <Sheet name={name} id={task} onClose={onClose}>
      <div className="walk">
        <div className="head"><div><h3 tabIndex={-1}>{name}</h3><p>What this shopper saw in {run.shop!.name}. The task: {told(run.shop!.product)}</p></div><CloseButton /></div>
        <Slides slides={slides} start={start}>{(at) => <p className="thinks">{all[at]?.thought && `The shopper thinks: “${all[at].thought}”`}</p>}</Slides>
      </div>
    </Sheet>
  );
}

const NAMES = { defender: "Defender, for the shop", detective: "Detective", code: "Checked without AI", person: "You" };

const SAID: Record<string, string> = { agrees: "also says it is a trick", objects: "says it is fair", stays: "still says it is a trick", "gives in": "now says it is fair" };

function Bubble({ run, turn }: { run: Run; turn: Turn }) {
  const [said, side] = word(turn);
  return <div className={`by-${turn.by} ${side}`}><b>{NAMES[turn.by]}: {SAID[said] ?? said}</b><Words run={run} text={turn.text} /></div>;
}

export function FindingSheet({ run, files, id, recorded, onAnswer, onNext, onClose }: {
  run: Run; files: string; id: string; recorded?: boolean; onAnswer: (id: string, say: Say, note: string) => Promise<void>; onNext: () => void; onClose: () => void;
}) {
  const f = run.findings[id]!, rule = run.rules[f.rule]!, walk = f.task ? run.walks[f.task] : undefined, all = walk && f.task ? lines(f.task, walk) : [];
  const [again, setAgain] = useState(false), [error, setError] = useState(""), [sending, setSending] = useState(false), [answered, setAnswered] = useState(""), [change, setChange] = useState("");
  const paired = f.strips.some(([, , box]) => box), hidden = f.strips.find(([, rows]) => rows.some(([, , trick]) => trick))?.[2]; // the words of the shop can be the big button, and the trick the small line next to it
  const slides = !walk ? [] : f.proof.flatMap(({ at, box }) => {
    const p = walk.pages[at], l = all[at];
    const words = `${count(walk, at)}${f.rule === "62" && l?.count ? `: clicks “${l.words}”` : ""}`;
    const marks = [box, String(hidden) === String(box) ? null : hidden].filter((b): b is Box => !!b);
    return p ? [{ src: files + p.picture, marks, hit: f.rule === "62" ? l?.at ?? null : null, words }] : [];
  });
  const halted = run.state === "stopped", talk = [...f.talk, ...(run.live[id] ?? [])], said = run.said[id], left = open(run).filter((i) => i !== id);
  const busy = (["defender", "detective"] as const).find((who) => run.working[`${who} ${id}`]);
  const answer = async (say: Say, note = "") => {
    setSending(true); setError("");
    try { await onAnswer(id, say, note); setAgain(false); setChange(""); setAnswered(id); } catch (e) { setError(why(e)); }
    setSending(false);
  };
  const result = useRef<HTMLDivElement>(null);
  useEffect(() => { if (answered === id) result.current?.scrollIntoView({ block: "nearest" }); }, [answered, id, said, f]); // on a phone it would appear out of view
  const source = ["23", "24"].includes(f.rule) ? `Article ${f.rule}` : `Annex I, point ${f.rule}`;
  const next = <div className="then"><button type="button" className="next" onClick={left.length ? onNext : onClose}>{left.length ? "Next one" : "Done"}</button>
    {!said && f.person && <button type="button" className="link" onClick={() => setChange(id)}>Change my answer</button>}</div>;
  const now = said?.say ?? (f.person ? (f.person.agree ? "agree" : "no") : ""), which = nth(run, id);

  const end = () => {
    if (now === "again") return <div className="result" ref={result}><p className="end">{halted ? "The test has stopped. When you go on, the agents look again with your note." : "The agents look again, with your note."}</p>{next}</div>;
    if (f.status === "suspected") return <p className="end">The agents are not done yet. Then it is your turn.</p>;
    if (f.status === "dropped") return <p className="end">This was dropped. You do not have to do anything.</p>;
    if (now === "no" && change !== id) return <div className="result" ref={result}><p className="end">You said: not a trick. It will not be in the report.</p>{next}</div>;
    if (now && change !== id) return (
      <div className="result" ref={result}><p className="end">You said: a trick. {f.fix ? "This is the fair version:" : halted ? "The test has stopped. When you go on, the Fixer writes a fair version." : "The Fixer writes a fair version now."}</p>
        {f.fix && <><p><Words run={run} text={f.fix.do} /></p>
          {f.fix.words && <div className="words"><q>{f.fix.words}</q><button type="button" className="link" onClick={(e) => { const b = e.currentTarget; void navigator.clipboard.writeText(f.fix!.words).then(() => { b.textContent = "Copied"; }); }}>Copy</button></div>}
          {!!f.fix.check.length && <p className="warn">Check this first: {f.fix.check.join(", ")} is nowhere in the shop.</p>}</>}
        {next}
      </div>
    );
    if (again) return (
      <form className="ask" onSubmit={(e: FormEvent<HTMLFormElement>) => { e.preventDefault(); void answer("again", String(new FormData(e.currentTarget).get("note"))); }}>
        <label htmlFor="note">What should the agents look at?</label>
        <textarea id="note" name="note" required maxLength={1000} rows={3} autoFocus />
        <div className="choose"><button type="submit" className="yes" disabled={sending}>Look again</button><button type="button" onClick={() => setAgain(false)}>Cancel</button></div>
      </form>
    );
    return (
      <div className="ask"><p className="end">{f.status === "disputed" ? "The agents do not agree. You decide:" : f.by === "code" ? "The Defender does not object. You decide:" : "Both agents say it is a trick. You decide:"}</p>
        <div className="choose three">
          <button type="button" disabled={sending} onClick={() => void answer("agree")}><b>It is a trick</b><span>Goes into the report, with a fair version.{!recorded && " Costs about 1 cent."}</span></button>
          <button type="button" disabled={sending} onClick={() => void answer("no")}><b>Not a trick</b><span>Stays out of the report.</span></button>
          {!recorded && <button type="button" disabled={sending} onClick={() => setAgain(true)}><b>Look again</b><span>Next, you write what they missed. Costs a few cents.</span></button>}
        </div>
        <p className="soft">You can change your answer later.{recorded && " On your own computer, you can also write a note, and the agents look again."}</p></div>
    );
  };

  return (
    <Sheet name={title(run, f)} id={id} onClose={onClose}>
      <div className={`find ${slides.length ? "" : "no-picture"}`}>
        {!!slides.length && <div className="see"><Slides key={id} slides={slides}>{(at) => { const { src, marks, hit } = slides[at]!, box = marks[0] ?? hit; return box && !paired && <Close src={src} box={box} />; }}</Slides>{!!f.strips.length && <Strips strips={f.strips} src={slides[0]!.src} />}</div>}
        <div className="say">
          <div className="head"><h3 tabIndex={-1}>{title(run, f).split(/(?<=\.) /).map((x) => <span key={x}>{x} </span>)}</h3><div className="tools">{which && <span>{which}</span>}<CloseButton /></div></div>
          {f.quote && f.rule !== "62" && <p className="quote">{run.shop!.name} writes: <q>{f.quote}</q></p>}
          <div className="law">
            <Law rule={rule} />
            <details><summary>The official words</summary><p>{rule.text}</p><p>{source} of the EU's proposal for a Digital Fairness Act.</p></details>
          </div>
          <div className="talk">
            {f.by === "code" ? <div className="by-code trick"><b>Counted, no AI</b>{HOW[f.rule]} No agent can talk a number away.</div> : <div className="by-detective trick"><b>Detective: says it is a trick</b><Words run={run} text={f.says} /></div>}
            {talk.map((t, i) => <Bubble key={i} run={run} turn={t} />)}
            {busy && <div className={`by-${busy}`}><b>{NAMES[busy]}</b><span className="dots" aria-label="is thinking"><i /><i /><i /></span></div>}
          </div>
          {f.by === "detective" && !!f.facts.length && <details className="facts" key={id} open={!f.strips.length}><summary>{many(f.facts.length, "fact")}, checked by the program and not by AI</summary><ul>{f.facts.map((x) => <li key={x}><Words run={run} text={x} /></li>)}</ul></details>}
          {end()}
          {error && <p role="alert" className="warn">{error}</p>}
        </div>
      </div>
    </Sheet>
  );
}
