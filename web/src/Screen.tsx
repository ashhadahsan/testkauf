// One test on the screen. The app shows a live one and the public page a recorded one, with the same parts.
import { useEffect, useState, type ReactNode } from "react";
import { FindingSheet, WalkSheet } from "./Finding.tsx";
import { Flow } from "./Flow.tsx";
import { Sign, go, route, swap } from "./parts.tsx";
import { Report } from "./Report.tsx";
import { TASKS, headline, open, type Run, type Say, type Task } from "./run.ts";
import { Tills } from "./Tills.tsx";

export function useRoute() {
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

export const Bar = ({ children }: { children?: ReactNode }) => (
  <div className="bar"><a className="brand" href="#"><svg viewBox="0 0 16 16" width="22" height="22" aria-hidden="true"><path d="M3 1h10v14l-2-2-1.500 2-1.500-2-1.500 2L5 13l-2 2z" /><path d="M3 1h2v14H3z" className="stripe" /></svg>Testkauf</a><span>{children}<LightSwitch /></span></div>
);

type Props = { run: Run; files: string; here: string; item?: string; recorded?: boolean; onAnswer: (id: string, say: Say, note: string) => Promise<void> };

/** What lies over the page: one finding, or everything that one shopper saw. here: the address below it. */
export function Over({ run, files, here, item, recorded, onAnswer }: Props) {
  const [task, start] = (item ?? "").split("-") as [Task, string?];
  const close = () => (history.state ? history.back() : swap(here));
  return (
    <>
      {item && run.findings[item] && <FindingSheet run={run} files={files} id={item} recorded={recorded} onAnswer={onAnswer} onClose={close} onNext={() => swap(`${here}/${open(run).filter((i) => i !== item)[0]}`)} />}
      {TASKS.includes(task) && run.walks[task] && <WalkSheet run={run} files={files} task={task} start={Number(start) || 0} onClose={close} />}
    </>
  );
}

export function Screen({ id, view, about, children, ...rest }: Omit<Props, "here"> & { id: string; view: string; about: ReactNode; children: ReactNode }) {
  const { run, files } = rest, here = `${id}/${view}`, say = headline(run), show = (x: string) => go(`${here}/${x}`);
  useEffect(() => { document.title = `${say} | Testkauf`; }, [say]);
  return (
    <>
      <header className="top">
        <h1 aria-live="polite">{say.split(/(?<=\.) /).map((x) => <span key={x}>{x} </span>)}</h1>
        <p className="about-run"><Sign shop={run.shop!} /> {about}</p>
        {children}
        <nav className="tabs" aria-label="Views">{([["shop", "In the shop"], ["agents", "The agents"], ["report", "The report"]] as const).map(([v, name]) => <a key={v} href={`#${id}/${v}`} aria-current={view === v ? "page" : undefined}>{name}</a>)}</nav>
      </header>
      <main>
        {view === "agents" ? <Flow run={run} onOpen={show} /> : view === "report" ? <Report run={run} files={files} onCheck={() => show(open(run)[0]!)} /> : <Tills run={run} files={files} onOpen={show} />}
      </main>
      <Over here={here} {...rest} />
    </>
  );
}
