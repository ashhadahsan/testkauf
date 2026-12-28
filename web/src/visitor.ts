// What a visitor of the public page can do without a server: leave the club, watch a recorded test and decide about it.
import { lines, open, step, type Event, type Fix, type Run, type Task } from "./run.ts";

/** The recording up to the moment where a person has to decide. The visitor decides, so what we said back then is left out. */
export function read(raw: string): { events: Event[]; fixes: Record<string, Fix>; usd: number } {
  const all = raw.trim().split("\n").map((line) => JSON.parse(line) as Event), stop = all.findIndex((e) => e.type === "end") + 1;
  return {
    events: all.slice(0, stop),
    fixes: Object.fromEntries(all.flatMap((e) => (e.type === "finding" && e.finding.fix ? [[e.id, e.finding.fix]] : []))),
    usd: Math.max(...all.map((e) => (e.type === "cost" ? e.usd : 0))),
  };
}

/** Milliseconds between two events. The Detective once thought for 76 seconds, and nobody wants to watch that. */
export const wait = (a: Event, b: Event) => Math.min(b.t - a.t, 2) * 1000;

/** What the visitor says about a finding. The fair version is the one that the Fixer wrote in the real test. */
export function decide(run: Run, id: string, agree: boolean, fixes: Record<string, Fix>, at: string): Event[] {
  const { fix: _, ...rest } = run.findings[id]!, fix = agree ? fixes[id] : undefined;
  const said: Event = { t: run.t, type: "finding", id, finding: { ...rest, person: { agree, at }, ...(fix && { fix }) } };
  return [said, { t: run.t, type: "end", state: open(step(run, said)).length ? "waiting" : "finished", text: "" }];
}

export const clicks = (run: Run, task: Task) => lines(task, run.walks[task]!).reduce((n, l) => n + l.count, 0);

export const verdict = (yours: number, shopper: number) =>
  yours > shopper ? `You needed ${yours} clicks. Our AI shopper needed ${shopper}, and there is no shorter way.`
  : `You needed ${yours} clicks, the same as our AI shopper. There is no shorter way.`;

/** One trick for each rule, all from our own shops. The test looks for every quote in the shops. */
export const EXAMPLES: Record<string, string> = {
  "12": "The product page says €6.50. A “Service fee” of €1.90 comes on the last page.",
  "13": "“This price ends in” 10 minutes. After that, the 10 minutes start again.",
  "14": "“Last chance! This offer ends soon.” It never says when.",
  "23": "You join online. To leave, you have to “send a signed letter”.",
  "24": "The button is there, but behind it: “This page is closed at the moment.”",
  "53": "“Only 2 left.” The shop has 140.",
  "54": "“Only 4 left” on every page until you pay.",
  "55": "“Gift wrap” for €3.90 is already ticked.",
  "56": "The button for no says: “No thanks, I like paying more.”",
  "57": "“Get one every month” is a big button. To buy just one, you have to find two tiny, pale words.",
  "58": "“Get our newsletter?” You say no, and the next page asks again.",
  "59": "“Do not tick this box if you do not want to miss our news.”",
  "60": "“Only €9.00” is huge. That you pay it every month is tiny.",
  "61": "“Your account needs your attention!” It is only an advert.",
  "62": "2 clicks to join the club, 9 clicks to leave it.",
};

/** The table of the README, with the three rounds added up. */
export const RESULTS: [name: string, code: string, one: string, team: string][] = [
  ["Tricks found, of 90", "30", "87", "88"],
  ["Fair things accused", "0", "0", "0"],
  ["Cost for one shop", "$0.02", "$0.08", "$0.09"],
  ["Time for one shop", "27 s", "81 s", "61 s"],
];

export const COMMANDS = `git clone https://github.com/ashhadahsan/testkauf && cd testkauf
npm --prefix web ci && npm --prefix web run build
uv run playwright install --only-shell chromium
uv run --env-file .env python -m walk`;
