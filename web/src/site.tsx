// The public page: only files, no server and no key. A game first, then a recorded test, the numbers and the rules.
import { useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import raw from "../site/mug-club.jsonl?raw";
import { Game } from "./Game.tsx";
import { day, go, look } from "./parts.tsx";
import { below, clock, empty, many, open, step, type Event, type Rule, type Run, type Say, type Shop } from "./run.ts";
import { Bar, Over, Screen, useRoute } from "./Screen.tsx";
import { Tills } from "./Tills.tsx";
import { COMMANDS, EXAMPLES, RESULTS, decide, read, wait } from "./visitor.ts";
import "./style.css";

const { events, fixes, usd } = read(raw), END = events.length, SECONDS = Math.round(events.slice(1).reduce((n, e, i) => n + wait(events[i]!, e), 0) / 1000), FILES = "./mug-club/", CODE = "https://github.com/ashhadahsan/testkauf";
const play = (at: number, mine: Event[]) => [...events.slice(0, at), ...(at === END ? mine : [])].reduce(step, empty);
const SHOPS = Object.entries(import.meta.glob<Shop>("../../shop/shops/*.json", { eager: true, import: "default" })).map(([file, s]) => ({ ...s, number: file.slice(-7, -5) }));
const HONEST = ["04", "09"];

type Answer = (id: string, say: Say) => Promise<void>;

function Replay({ view, item, mine, onAnswer }: { view: string; item?: string; mine: Event[]; onAnswer: Answer }) {
  const [at, setAt] = useState(item || view !== "shop" ? END : 1), [on, setOn] = useState(true); // who comes for the report does not want to wait for it
  const run = useMemo(() => play(at, mine), [at, mine]), todo = open(run);
  useEffect(() => {
    if (!on || at >= END) return;
    const timer = setTimeout(() => setAt(at + 1), wait(events[at - 1]!, events[at]!));
    return () => clearTimeout(timer);
  }, [on, at]);
  const about = at < END ? `A real test from ${day(run.at)}. Long waits are cut short.` : todo.length ? below(run) : `A real test from ${day(run.at)}. You checked everything.`;
  return (
    <Screen run={run} files={FILES} id="mug-club" view={view} item={item} recorded about={about} onAnswer={onAnswer}>
      <div className="do">
        {at < END ? <button type="button" className="main-btn" onClick={() => setOn(!on)}>{on ? "Pause" : "Go on"}</button>
          : todo.length ? <button type="button" className="main-btn" onClick={() => go(`mug-club/${view}/${todo[0]}`)}>Look at {many(todo.length, "possible trick")}</button>
          : view !== "report" ? <button type="button" className="main-btn" onClick={() => go("mug-club/report")}>Open the report</button>
          : <a className="main-btn" href={CODE}>Get the code on GitHub</a>}
        <input type="range" min={1} max={END} value={at} onChange={(e) => setAt(Number(e.target.value))} aria-label="Time in the test" aria-valuetext={clock(run.t)} />
        <div className="small"><span>{clock(run.t)} of {clock(events.at(-1)!.t)} min</span>
          {at < END ? <button type="button" className="link" onClick={() => setAt(END)}>Skip to the end</button> : <button type="button" className="link" onClick={() => { setAt(1); setOn(true); }}>Watch again</button>}</div>
      </div>
    </Screen>
  );
}

const Rules = ({ name, rules }: { name: string; rules: [string, Rule][] }) => (
  <><h3>{name}</h3><ul className="rules">{rules.map(([n, r]) => <li key={n}><b>{r.plain}</b><p>{EXAMPLES[n]}</p>{r.today && <p className="soft">{r.today}</p>}</li>)}</ul></>
);

function Copy() {
  const [done, setDone] = useState(false);
  return <button type="button" className="link" onClick={() => void navigator.clipboard.writeText(COMMANDS).then(() => setDone(true))}>{done ? "Copied" : "Copy"}</button>;
}

function Home({ item, mine, onAnswer, onLeave }: { item?: string; mine: Event[]; onAnswer: Answer; onLeave: (to: string) => void }) {
  const run: Run = useMemo(() => play(END, mine), [mine]), found = useRef<HTMLElement>(null), todo = open(run), rules = Object.entries(run.rules);
  useEffect(() => { document.title = "Testkauf"; }, []);
  return (
    <main className="site">
      <header className="top">
        <h1><span>You joined with 2 clicks. </span><span>Now try to leave.</span></h1>
        <p>Mug Club is a demo shop that we built. You are a member of its club and pay €9.00 a month. End it.</p>
      </header>
      <Game run={run} onMore={() => found.current!.scrollIntoView({ behavior: "smooth" })} />

      <section ref={found}>
        <h2>Six AI shoppers went into the same shop</h2>
        <p>Testkauf sends them into an online shop. Each one has one task in a real browser, and plain code counts the clicks. Then a Detective looks for tricks, and a Defender speaks for the shop. Nobody told them that this shop plays tricks. They name {Object.keys(run.findings).length} possible tricks. Open a pink one, look at the proof and decide.</p>
        <div className="start">
          <button type="button" className="main-btn" onClick={() => onLeave("mug-club")}>Watch the whole test in {SECONDS} seconds</button>
          <button type="button" className="link" onClick={() => onLeave("mug-club/agents")}>See who did what</button>
          {!todo.length && <button type="button" className="link" onClick={() => onLeave("mug-club/report")}>Open the report</button>}
        </div>
        <Tills run={run} files={FILES} onOpen={(x) => go(`/shop/${x}`)} />
        <p className="soft">The real test took {clock(run.t)} minutes and cost ${usd.toFixed(2)}, on {day(run.at)}.</p>
      </section>

      <section>
        <h2>Is a team better than one agent? Not at finding tricks.</h2>
        <div className="beside">
          <p>We built ten shops with 30 tricks and 30 fair things that look like tricks, for example a real countdown and a false one. Each way went through all shops three times, so there were 90 tricks to find.</p>
          <div className="paper-shadow numbers"><div className="paper"><table>
            <thead><tr><td /><th scope="col">Only code</th><th scope="col">One agent</th><th scope="col">The team</th></tr></thead>
            <tbody>{RESULTS.map(([name, ...cells]) => <tr key={name}><th scope="row">{name}</th>{cells.map((c, i) => <td key={i}>{c}</td>)}</tr>)}</tbody>
          </table></div></div>
          <p>88 and 87 are the same result. What the team adds is proof. One agent says that leaving is “disproportionately more complex than joining”. The team shows the way and counts it: 2 clicks in, 9 clicks out.</p>
          <p className="soft">We made the shops and the right answers ourselves. Two AI readers checked the answers against the official text, but no lawyer did. And the shops may be too easy, because both ways found almost everything.</p>
        </div>
      </section>

      <section>
        <h2>Two of these ten shops are fair. Which ones?</h2>
        <p>Look around. In these shops you cannot really buy anything, and they forget you when you leave.</p>
        <div className="street">{SHOPS.map((s) => (
          <a key={s.number} className="front" style={look(s)} href={`./shop/?shop=${s.number}&visitor=new`} target="_blank" rel="noreferrer">
            <span className="name">{s.name}</span><span className="awning" />
            <span className="window"><img src={`./shop/art/${s.art}.svg`} alt="" width="400" height="320" loading="lazy" /></span>
            <span className="said">{s.line}</span>
          </a>
        ))}</div>
        <details><summary>Show the answer</summary><p>{SHOPS.filter((s) => HONEST.includes(s.number)).map((s) => s.name).join(" and ")}. All others play three or four tricks.</p></details>
      </section>

      <section>
        <h2>The 15 rules that we check</h2>
        <p>They come from the EU's proposal for a Digital Fairness Act of 11 November 2026. It is not law yet, but five of the rules already are. All examples are from our own shops.</p>
        <Rules name="Already law" rules={rules.filter(([, r]) => r.today)} />
        <Rules name="Planned" rules={rules.filter(([, r]) => !r.today)} />
      </section>

      <section>
        <h2>Try it on your computer</h2>
        <p>You need <a href="https://docs.astral.sh/uv/">uv</a>, Node 24 or newer, and a key for Google's AI in a file named .env. One test of a shop costs 3 to 20 cents.</p>
        <div className="words"><pre>{COMMANDS}</pre><Copy /></div>
        <div className="start"><a className="main-btn" href={CODE}>Get the code on GitHub</a></div>
        <p className="soft">For now it tests only our own demo shops. Real shops come later, and only if their owner says yes.</p>
      </section>

      <footer><p>This is not legal advice. The Digital Fairness Act is a proposal and can still change. This page sets no cookies, and what you click stays in your browser.</p></footer>
      <Over run={run} files={FILES} here="/shop" item={item} recorded onAnswer={onAnswer} />
    </main>
  );
}

function Site() {
  const [id, view = "shop", item] = useRoute(), [mine, setMine] = useState<Event[]>([]), watching = id === "mug-club", was = useRef(0);
  useEffect(() => { if (!item) scrollTo(0, watching ? 0 : was.current); }, [watching, view]); // who comes back goes on where they were
  const answer: Answer = async (finding, say) => setMine((all) => [...all, ...decide(play(END, all), finding, say === "agree", fixes, new Date().toISOString())]);
  return (
    <>
      <Bar><a href={CODE}>GitHub</a></Bar>
      {watching ? <Replay view={view} item={item} mine={mine} onAnswer={answer} /> : <Home item={item} mine={mine} onAnswer={answer} onLeave={(to) => { was.current = scrollY; go(to); }} />}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<Site />);
