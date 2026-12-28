import { useCallback, useEffect, useReducer, useRef, useState, type FormEvent } from "react";
import { FindingSheet, WalkSheet } from "./Finding.tsx";
import { Flow } from "./Flow.tsx";
import { Sign, Strips, go, look, route, swap, time, why } from "./parts.tsx";
import { Report } from "./Report.tsx";
import { TASKS, below, call, clock, cut, empty, follow, headline, many, open, step, type Event, type Run, type Say, type Shop, type State, type Strip, type Task } from "./run.ts";
import { Tills } from "./Tills.tsx";

type Brief = { id: string; shop: string; at: string; state: State; open: number; agreed: number; usd: number };
type Status = { ready: boolean; limit: number; whole: number; spent: number; shops: Shop[]; runs: Brief[] };

function useRoute() {
  const [at, setAt] = useState(route);
  useEffect(() => {
    const on = () => setAt(route());
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  return at;
}

function LightSwitch() {
  const [dark, setDark] = useState(() => { const set = document.documentElement.style.colorScheme; return set ? set === "dark" : matchMedia("(prefers-color-scheme: dark)").matches; });
  const flip = () => { const now = dark ? "light" : "dark"; document.documentElement.style.colorScheme = now; localStorage.setItem("light", now); setDark(!dark); };
  return <button type="button" className="link" onClick={flip}>{dark ? "Light mode" : "Dark mode"}</button>;
}

/** The time since the start. It goes on between two events. */
function Clock({ t }: { t: number }) {
  const [more, setMore] = useState(0);
  useEffect(() => {
    const from = Date.now(), timer = setInterval(() => setMore((Date.now() - from) / 1000), 500);
    return () => { clearInterval(timer); setMore(0); };
  }, [t]);
  return clock(t + more);
}

const reduce = (run: Run, e: Event[] | "cut"): Run => (e === "cut" ? cut(run) : e.reduce(step, run));

function Test({ id, view, item }: { id: string; view: string; item?: string }) {
  const [run, send] = useReducer(reduce, empty), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const has = useRef(0), stop = useRef<AbortController>(null);
  const listen = useCallback(async () => {
    stop.current?.abort();
    const mine = (stop.current = new AbortController());
    setError("");
    try {
      await follow(id, has.current, (events) => { has.current += events.length; send(events); }, mine.signal);
      if (!mine.signal.aborted) send("cut");
    } catch (e) { if (!mine.signal.aborted) setError(why(e)); }
  }, [id]);
  useEffect(() => { void listen(); return () => stop.current?.abort(); }, [listen]);
  const say = headline(run);
  useEffect(() => { document.title = run.shop ? `${say} | Testkauf` : "Testkauf"; }, [say, run.shop]);

  if (!run.shop) return <main className="top"><h1>{error ? "This test does not open" : ""}</h1><p>{error}</p>{error && <a href="#">All shops</a>}</main>;
  const files = `./api/runs/${id}/pictures/`, here = `${id}/${view}`, todo = open(run);
  const close = () => (history.state ? history.back() : swap(here));
  const press = async (what: "go" | "stop") => { setBusy(true); try { await call(`./api/runs/${id}/${what}`, {}); void listen(); } catch (e) { setError(why(e)); } setBusy(false); };
  const answer = async (finding: string, said: Say, note: string) => { await call(`./api/runs/${id}/answers`, { id: finding, say: said, note }); void listen(); };
  const check = () => go(`${here}/${todo[0]}`);
  const [task, start] = (item ?? "").split("-") as [Task, string?];
  const walking = !run.measured && !Object.keys(run.findings).length;
  return (
    <>
      <header className="top">
        <h1 aria-live="polite">{say.split(/(?<=\.) /).map((x) => <span key={x}>{x} </span>)}</h1>
        <p className="about-run"><Sign shop={run.shop} /> {run.state === "stopped" ? run.text : run.state === "waiting" && todo.length ? below(run) : `${run.state === "finished" ? "Tested" : "Started"} on ${time(run.at)}`}</p>
        <div className="do">
          {run.state === "stopped" ? <button type="button" className="main-btn" disabled={busy} onClick={() => void press("go")}>Go on</button>
            : todo.length ? <button type="button" className="main-btn" onClick={check}>Look at {many(todo.length, "possible trick")}</button>
            : run.state === "finished" && view !== "report" ? <button type="button" className="main-btn" onClick={() => go(`${id}/report`)}>Open the report</button>
            : run.state === "finished" ? <a className="main-btn" href="#">New test</a>
            : <button type="button" className="main-btn" disabled>{walking ? "Shopping" : "Checking"}, <Clock t={run.t} /></button>}
          <div className="small"><span>Cost: ${run.usd.toFixed(2)}, stops at ${run.limit.toFixed(2)}</span>{run.state === "running" && <button type="button" className="link" disabled={busy} onClick={() => void press("stop")}>Stop</button>}</div>
        </div>
        {error && <p role="alert" className="warn">{error} <button type="button" className="link" onClick={() => void listen()}>Try again</button></p>}
        <nav className="tabs" aria-label="Views">{([["shop", "In the shop"], ["agents", "The agents"], ["report", "The report"]] as const).map(([v, name]) => <a key={v} href={`#${id}/${v}`} aria-current={view === v ? "page" : undefined}>{name}</a>)}</nav>
      </header>
      <main>
        {view === "agents" ? <Flow run={run} onOpen={(x) => go(`${here}/${x}`)} /> : view === "report" ? <Report run={run} files={files} onCheck={check} /> : <Tills run={run} files={files} onOpen={(x) => go(`${here}/${x}`)} />}
      </main>
      {item && run.findings[item] && <FindingSheet run={run} files={files} id={item} onAnswer={answer} onClose={close} onNext={() => swap(`${here}/${todo.filter((i) => i !== item)[0]}`)} />}
      {TASKS.includes(task) && run.walks[task] && <WalkSheet run={run} files={files} task={task} start={Number(start) || 0} onClose={close} />}
    </>
  );
}

function result(r: Brief) {
  if (r.state === "waiting") return `${many(r.open, "possible trick waits", "possible tricks wait")} for you`;
  if (r.state === "finished") return r.agreed ? many(r.agreed, "trick") : "No tricks";
  return r.state === "running" ? "Running now" : "Stopped";
}

// Several agents ask at the same time, and the app keeps the most that each answer can cost. So a test needs more than it spends.
const SAFE = 0.4;

// The real clicks of the shopper in Mug Club.
const SAMPLE: Strip[] = [
  ["Joins the club", ["Join the club", "Start membership"].map((x) => [x, "1", false])],
  ["Leaves the club", ["My account", "Terminate the contract here", "Yes, I am sure", "I have enough", "No thanks", "No, I want to leave", "No thanks", "Go on", "Confirm the contract termination"].map((x) => [x, "1", true])],
];

function Home() {
  const [status, setStatus] = useState<Status | null>(null), [error, setError] = useState(""), [pick, setPick] = useState("01"), [busy, setBusy] = useState(false);
  useEffect(() => { document.title = "Testkauf"; call<Status>("./api/status").then(setStatus, (e) => setError(why(e))); }, []);
  const shop = status?.shops.find((s) => s.number === pick), rest = status ? Math.max(0, status.whole - status.spent) : 0;
  const start = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true); setError("");
    try { go((await call<{ id: string }>("./api/runs", { shop: pick })).id); } catch (x) { setError(why(x)); setBusy(false); }
  };
  return (
    <main className="home">
      <header className="top">
        <h1>Send six AI shoppers into a shop</h1>
        <p>They buy, join the club, leave it again, send things back, say no to everything and read the messages. Two more agents then argue about everything that looks like a trick: a Detective, and a Defender who speaks for the shop. Their 15 rules come from the EU's plan for a Digital Fairness Act, and some of them are already law. You see the proof, and you decide.</p>
        <figure className="sample"><Strips strips={SAMPLE} /><figcaption>Joining takes 2 clicks, leaving takes 9. Found in one of these shops.</figcaption></figure>
      </header>
      {status && (
        <form onSubmit={start}>
          <fieldset className="street"><legend>Which shop? These are our own demo shops, so we also know their true stock and sales numbers. Some of them play tricks, and nobody told the agents which. Real shops come later, and only if their owner says yes.</legend>
            {status.shops.map((s) => (
              <label key={s.number} className="front" style={look(s)}>
                <input type="radio" name="shop" value={s.number} checked={pick === s.number} onChange={() => setPick(s.number)} />
                <span className="name">{s.name}</span><span className="awning" />
                <span className="window"><img src={`./shop/art/${s.art}.svg`} alt="" width="400" height="320" /></span>
                <span className="said">{s.line}</span>
              </label>
            ))}
          </fieldset>
          <div className="start">
            <button type="submit" className="main-btn" disabled={busy || !status.ready}>Send them to {shop?.name}</button>
            {error && <p role="alert" className="warn">{error}</p>}
            <a href={`./shop/?shop=${pick}`} target="_blank" rel="noreferrer">Look at this shop yourself</a>
          </div>
          <div className="price">
            <p>One test costs $0.03 to $0.20, and it stops at ${status.limit.toFixed(2)}. You pay this to Google, because the agents use Google's AI. {status.ready ? "Your key for it is already in place." : ""}</p>
            <p>All tests together stop at ${status.whole.toFixed(2)}, and ${status.spent.toFixed(2)} of that is spent.</p>
            {rest < SAFE && <p className="warn">Only ${rest.toFixed(2)} is left, so a new test can stop in the middle. To raise the limit, close the app and start it again with WHOLE_LIMIT=5 in front of the command.</p>}
            {!status.ready && <p className="warn">The agents need a key. That is a kind of password for Google's AI, and you get one at <a href="https://aistudio.google.com/apikey" target="_blank" rel="noreferrer">aistudio.google.com</a>. Write GEMINI_API_KEY= and the key into the file .env, and start the app again.</p>}
          </div>
        </form>
      )}
      {error && !status && <p role="alert" className="warn">{error}</p>}
      {!!status?.runs.length && (
        <section className="earlier"><h2>Earlier tests</h2>
          <ul>{status.runs.map((r) => {
            const s = status.shops.find((x) => x.number === r.id.slice(0, 2));
            return <li key={r.id}><a href={`#${r.id}`}>{s ? <Sign shop={s} /> : r.shop}<b>{result(r)}</b><span>{time(r.at)}</span><span>${r.usd.toFixed(2)}</span></a></li>;
          })}</ul>
        </section>
      )}
    </main>
  );
}

export function App() {
  const [id, view = "shop", item] = useRoute();
  useEffect(() => { if (!item) scrollTo(0, 0); }, [id, view]);
  return (
    <>
      <div className="bar"><a className="brand" href="#"><svg viewBox="0 0 16 16" width="22" height="22" aria-hidden="true"><path d="M3 1h10v14l-2-2-1.500 2-1.500-2-1.500 2L5 13l-2 2z" /><path d="M3 1h2v14H3z" className="stripe" /></svg>Testkauf</a><LightSwitch /></div>
      {id ? <Test key={id} id={id} view={view} item={item} /> : <Home />}
    </>
  );
}
