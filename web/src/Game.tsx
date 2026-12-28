// The visitor is a member of the club and tries to leave it, in the real demo shop. Each click prints on a receipt.
import { useEffect, useRef, useState, type SyntheticEvent } from "react";
import { Sign } from "./parts.tsx";
import { lines, many, type Run } from "./run.ts";
import { clicks, verdict } from "./visitor.ts";

const FAIR = 3; // clicks to leave the club of shop 04, which plays no tricks

const Rows = ({ words }: { words: string[] }) => words.map((w, i) => <div key={i} className="line fresh"><span>{w}</span><span>1</span></div>);

function Round({ run, onAgain, onMore }: { run: Run; onAgain: () => void; onMore: () => void }) {
  const [mine, setMine] = useState<string[]>([]), [out, setOut] = useState(false), result = useRef<HTMLDivElement>(null);
  const way = (task: "join" | "leave") => lines(task, run.walks[task]!).filter((l) => l.count).map((l) => l.words);
  useEffect(() => { if (out) result.current?.scrollIntoView({ block: "nearest" }); }, [out]); // on a phone it is below the shop
  const watch = (e: SyntheticEvent<HTMLIFrameElement>) => {
    const shop = e.currentTarget.contentWindow!;
    shop.addEventListener("click", ({ target }) => {
      const thing = (target as Element).closest("a, button");
      if (thing) setMine((all) => [...all, (thing.ariaLabel ?? thing.textContent).trim()]);
    }, true);
    shop.addEventListener("hashchange", () => { if (shop.location.hash === "#left") setOut(true); });
  };
  return (
    <div className="game">
      <div className="till">
        <div className="label"><Sign shop={run.shop!} /><span className="now" aria-live="polite">{out ? "You are out" : many(mine.length, "click")}</span></div>
        <iframe src="./shop/index.html?shop=01&visitor=member" title="Mug Club, a demo shop" onLoad={watch} inert={out} />
      </div>
      <div className="printer">
        <div className="till"><div className="label"><h2>Your receipt</h2></div><div className="slot" /></div>
        <div className="paper-shadow"><div className="paper">
          <p className="told">You joined the club</p>
          <Rows words={way("join")} />
          <p className="told">{out ? "You left the club" : "You try to leave it"}</p>
          <Rows words={mine} />
          <div className="sum"><span>Clicks to leave</span><span>{mine.length}</span></div>
        </div></div>
        {out ? (
          <div className="verdict" ref={result}>
            <p><b>{verdict(mine.length, clicks(run, "leave"))}</b></p>
            <p>In a fair shop of ours, it takes {FAIR}.</p>
            <button type="button" className="main-btn" onClick={onMore}>See what our shoppers found</button>
            <button type="button" className="link" onClick={onAgain}>Play again</button>
          </div>
        ) : <details key="way"><summary>Show me the way out</summary><ol>{way("leave").map((w, i) => <li key={i}>{w}</li>)}</ol></details>}
      </div>
    </div>
  );
}

export function Game({ run, onMore }: { run: Run; onMore: () => void }) {
  const [round, setRound] = useState(0);
  return <Round key={round} run={run} onAgain={() => setRound(round + 1)} onMore={onMore} />;
}
