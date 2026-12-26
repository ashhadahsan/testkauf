// The shop: one till for each shopper, and its receipt prints while it walks.
import { useState } from "react";
import { Shot } from "./parts.tsx";
import { SHOPPERS, TASKS, colour, holds, lines, proofs, sorted, standing, title, type Run, type Task } from "./run.ts";

type Props = { run: Run; files: string; onOpen: (item: string) => void };

function Till({ run, files, onOpen, task }: Props & { task: Task }) {
  const [pick, setPick] = useState<number | null>(null);
  const walk = run.walks[task], all = walk ? lines(task, walk) : [], stripes = proofs(run, task);
  const shown = (pick !== null && all[pick]) || all.at(-1); // the newest click, or the line you point at
  const page = walk?.pages[shown?.page ?? 0], { name, told } = SHOPPERS[task];
  const back = run.measured !== null || Object.keys(run.findings).length > 0; // everybody is out of the shop
  const found = sorted(run).filter((i) => run.findings[i]!.task === task), elsewhere = Object.values(run.findings).some(holds);
  const clicks = all.reduce((n, l) => n + l.count, 0);
  return (
    <li onPointerLeave={() => setPick(null)}>
      <section className="till">
        <div className="label"><h2>{name}</h2><span className="now">{!walk ? (back ? "" : "waits") : walk.ended ? "" : `page ${walk.pages.length}`}</span></div>
        {page ? (
          <button type="button" className="screen" aria-label={`${name}: look at the pages`} onClick={() => onOpen(`${task}-${shown?.page ?? 0}`)}>
            <Shot src={files + page.picture} alt="" hit={shown?.at} />
          </button>
        ) : <p className="screen none">{task === "leave" && back ? "Nobody joined, so nobody can leave." : task === "leave" ? "First somebody has to join." : run.state === "stopped" ? "Goes in when you go on." : "Goes in now."}</p>}
        <p className="thinks">{shown?.thought || (run.state === "running" && !walk?.ended ? "…" : "")}</p>
        <div className="slot" />
      </section>
      <div className="paper-shadow"><div className="paper">
        <p className="told">{told(run.shop?.product ?? "thing")}</p>
        {all.map((l, i) => (
          <button key={i} type="button" className={`line fresh ${stripes.has(l.page) ? "proof" : ""}`} aria-current={shown === l} aria-haspopup="dialog"
            onPointerEnter={(e) => { if (e.pointerType === "mouse" && walk?.ended) setPick(i); }} onFocus={() => setPick(i)} onClick={() => onOpen(`${task}-${l.page}`)}>
            <span>{l.words}</span><span>{l.count || ""}</span>
          </button>
        ))}
        {walk?.ended && <div className="sum fresh"><span>Clicks</span><span>{clicks}</span></div>}
        {walk?.ended && (run.state === "waiting" || run.state === "finished") && !stripes.size && <p className="fine fresh">{elsewhere ? "Nothing new" : "Nothing to report"}</p>}
        {found.map((i) => (
          <button key={i} type="button" className={`tag fresh ${colour(run, i)}`} aria-haspopup="dialog" onClick={() => onOpen(i)}>
            <b>{title(run, run.findings[i]!)}</b><span>{standing(run, i)}</span>
          </button>
        ))}
      </div></div>
    </li>
  );
}

export const Tills = (props: Props) => (
  <>
    <p className="legend">Each line with a number is one click. A pink edge marks a click on a page with a trick. Each trick is on one receipt only.</p>
    <ul className="tills">{TASKS.map((t) => <Till key={t} task={t} {...props} />)}</ul>
  </>
);
