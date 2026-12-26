// One page for the owner of the shop. It prints.
import { Close, Law, Strips, Words, day } from "./parts.tsx";
import { HOW, TASKS, claims, lines, many, open, ranked, seen, title, type Run } from "./run.ts";

export function Report({ run, files, onCheck }: { run: Run; files: string; onCheck: () => void }) {
  const all = Object.values(run.findings), tricks = ranked(run), left = open(run).length, name = run.shop!.name;
  const walks = TASKS.flatMap((t) => (run.walks[t] ? [[t, run.walks[t]] as const] : []));
  const clicks = walks.reduce((n, [t, w]) => n + lines(t, w).reduce((m, l) => m + l.count, 0), 0), pages = walks.reduce((n, [, w]) => n + w.pages.length, 0);
  const bad = new Set(all.filter((f) => f.status !== "dropped").map((f) => f.rule)), unclear = (run.measured ?? []).filter((m) => m.verdict === "unclear" && !bad.has(m.rule));
  const fine = Object.keys(run.rules).filter((n) => !bad.has(n) && !unclear.some((m) => m.rule === n));
  const ready = run.state === "finished";
  return (
    <article className="report">
      <header><p>Testkauf, {day(run.at)}</p><h2>Test report for {name}</h2>
        <p><b>{tricks.length ? many(tricks.length, "trick") : "No tricks"}{ready ? "." : " so far."}</b> Six AI shoppers walked through the shop: {many(clicks, "click")} on {many(pages, "page")}. {claims(run)}</p>
        {!!left && <p className="wait">{many(left, "possible trick")} still {left === 1 ? "waits" : "wait"} for you. <button type="button" className="link" onClick={onCheck}>Look at {left === 1 ? "it" : "them"}</button></p>}
      </header>
      {!!tricks.length && <ol>{tricks.map((i) => {
        const f = run.findings[i]!, rule = run.rules[f.rule]!, p = f.proof[0], page = f.task && p ? run.walks[f.task]?.pages[p.at] : undefined, src = page && files + page.picture, paired = f.strips.some(([, , box]) => box);
        return (
          <li key={i}>
            <h3>{title(run, f)}</h3>
            {f.by === "detective" && <p><Words run={run} text={f.says} /></p>}
            {f.rule === "62" ? <p>The way to a no: {f.quote.split(" > ").map((x) => `“${x}”`).join(", ")}.</p>
              : src && p?.box && <figure>{!paired && <Close src={src} box={p.box} />}<figcaption>{seen(run, f)}</figcaption></figure>}
            {f.by === "detective" && !!f.strips.length && <Strips strips={f.strips} src={src} />}
            {f.by === "code" && <p>{HOW[f.rule]}</p>}
            <Law rule={rule} />
            {f.fix && <p className="fair"><b>Fair version.</b> <Words run={run} text={f.fix.do} />{f.fix.words && <> New words: {f.fix.words.split(/\n+/).map((x, k) => <span key={k}>{!!k && ", "}<q>{x}</q></span>)}</>}{!!f.fix.check.length && <> Check first: {f.fix.check.join(", ")} is nowhere in the shop.</>}</p>}
          </li>
        );
      })}</ol>}
      {!!unclear.length && <section><h3>Could not be checked</h3><ul>{unclear.map((m, i) => <li key={i}>{run.rules[m.rule]?.name}. {m.says}</li>)}</ul></section>}
      {!!fine.length && <section><h3>No trick found for these rules</h3><ul>{fine.map((n) => <li key={n}>{run.rules[n]!.plain}.</li>)}</ul></section>}
      <footer><p>This is a hint from a program that uses AI. It can miss tricks, it can be wrong, and it is no legal advice. The rules come from the EU's proposal for a Digital Fairness Act of 11 November 2026.</p>
        <button type="button" className="main-btn" onClick={() => print()}>Print or save as PDF</button></footer>
    </article>
  );
}
