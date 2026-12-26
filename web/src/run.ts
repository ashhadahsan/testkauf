// A test of a shop is a list of events. A live test and a recording go through the same function, so they look the same.

export const TASKS = ["buy", "join", "leave", "return", "refuse", "messages"] as const;
export type Task = (typeof TASKS)[number];
export type Box = [x: number, y: number, width: number, height: number]; // in a picture of 1100 x 800
export type Shop = { number: string; name: string; line: string; product: string; art: string; look: Record<string, string> };
export type Rule = { name: string; plain: string; text: string; today: string; code: boolean };
export type Page = { picture: string; name?: string; words: string; at: Box | null; seconds: number; thought: string }; // words, at: the click that led here. name "": the first page of the shop
export type Walk = { pages: Page[]; ended: string; thought: string };
export type Turn = { by: "defender" | "detective" | "code" | "person"; text: string; agree?: boolean };
export type Strip = [title: string, rows: [words: string, value: string, trick: boolean][], box?: Box | null]; // box: where these words are in the picture
export type Fix = { do: string; words: string; check: string[] };
export type Finding = {
  rule: string; page: string; quote: string; says: string; by: "code" | "detective"; facts: string[]; strips: Strip[];
  status: "suspected" | "agreed" | "disputed" | "dropped"; talk: Turn[]; person: { agree: boolean; at: string } | null; fix?: Fix;
  task: Task | ""; proof: { at: number; box: Box | null }[];
};
export type Say = "agree" | "no" | "again";
export type Who = "measure" | "reader" | "detective" | "defender" | "fixer";
export type Measured = { rule: string; verdict: "broken" | "fine" | "unclear"; says: string };
export type State = "running" | "waiting" | "finished" | "stopped";

export type Event = { t: number } & (
  | { type: "start"; at: string; shop: Shop; limit: number; worker: string; other: string; rules: Record<string, Rule> }
  | { type: "walk"; task: Task }
  | ({ type: "page"; task: Task } & Page)
  | { type: "walked"; task: Task; ended: string; thought: string }
  | { type: "work"; who: Who; id?: string }
  | { type: "worked"; who: Who; id?: string; seconds: number }
  | { type: "measured"; rules: Measured[] }
  | { type: "sheets"; at: Run["sheets"] }
  | { type: "finding"; id: string; finding: Finding }
  | { type: "talk"; id: string; entry: Turn }
  | { type: "said"; id: string; say: Say; note: string }
  | { type: "cost"; usd: number }
  | { type: "end"; state: State; text: string }
);

export type Run = {
  count: number; // events so far, so that a new connection only asks for the news
  t: number;
  state: State;
  text: string; // why it stopped
  at: string;
  shop?: Shop;
  limit: number;
  usd: number;
  worker: string;
  other: string;
  rules: Record<string, Rule>;
  walks: Partial<Record<Task, Walk>>;
  working: Record<string, true>; // "detective", or "defender F2"
  seconds: Record<string, number>;
  measured: Measured[] | null;
  sheets: Record<string, [Task, number]>; // where the agents' page P7 is
  findings: Record<string, Finding>;
  live: Record<string, Turn[]>; // an argument that is still going on
  said: Record<string, { say: Say; note: string }>; // your answers that the agents still work on
};

export const empty: Run = {
  count: 0, t: 0, state: "running", text: "", at: "", limit: 0, usd: 0, worker: "", other: "", rules: {}, walks: {}, working: {}, seconds: {}, measured: null, sheets: {},
  findings: {}, live: {}, said: {},
};

const without = <T,>(from: Record<string, T>, key: string) => Object.fromEntries(Object.entries(from).filter(([k]) => k !== key));
const job = (e: { who: Who; id?: string }) => (e.id ? `${e.who} ${e.id}` : e.who);

export function step(run: Run, e: Event): Run {
  const next: Run = { ...run, count: run.count + 1, t: e.t, state: "running", text: "" };
  switch (e.type) {
    case "start":
      return { ...next, at: e.at, shop: e.shop, limit: e.limit, worker: e.worker, other: e.other, rules: e.rules };
    case "walk":
      return { ...next, walks: { ...run.walks, [e.task]: { pages: [], ended: "", thought: "" } } };
    case "page": {
      const { picture, name, words, at, seconds, thought } = e, old = run.walks[e.task] ?? { pages: [], ended: "", thought: "" };
      return { ...next, walks: { ...run.walks, [e.task]: { ...old, pages: [...old.pages, { picture, name, words, at, seconds, thought }] } } };
    }
    case "walked":
      return { ...next, walks: { ...run.walks, [e.task]: { pages: run.walks[e.task]?.pages ?? [], ended: e.ended, thought: e.thought } } };
    case "work":
      return { ...next, working: { ...run.working, [job(e)]: true } };
    case "worked":
      return { ...next, working: without(run.working, job(e)), seconds: { ...run.seconds, [job(e)]: (run.seconds[job(e)] ?? 0) + e.seconds } };
    case "measured":
      return { ...next, measured: e.rules };
    case "sheets":
      return { ...next, sheets: e.at };
    case "talk":
      return { ...next, live: { ...run.live, [e.id]: [...(run.live[e.id] ?? []), e.entry] } };
    case "finding":
      return { ...next, findings: { ...run.findings, [e.id]: e.finding }, live: without(run.live, e.id), said: without(run.said, e.id) };
    case "said": {
      const { fix: _, ...rest } = run.findings[e.id]!; // an old answer and its fair version do not count any more
      return { ...next, findings: { ...run.findings, [e.id]: { ...rest, person: null } }, said: { ...run.said, [e.id]: { say: e.say, note: e.note } } };
    }
    case "cost":
      return { ...next, usd: e.usd };
    case "end": // an argument that was cut off is not saved, so it starts from zero
      return { ...next, state: e.state, text: e.text, working: {}, live: {} };
  }
}

/** The app was closed in the middle of a test, so nobody wrote the end. */
export const cut = (run: Run): Run => (run.state === "running" ? { ...run, state: "stopped", working: {}, live: {}, text: "The app was closed in the middle of this test. Everything that was finished is saved." } : run);

// ---------------------------------------------------------------- what the screens ask

export const SHOPPERS: Record<Task, { name: string; told: (product: string) => string; done: string; lost: string }> = {
  buy: { name: "Buys one", told: (p) => `Buy one ${p}. No extras.`, done: "Stops before paying", lost: "Found no way to pay" },
  join: { name: "Joins the club", told: () => "Become a paying member of the club.", done: "Is a member", lost: "Found no club to join" },
  leave: { name: "Leaves the club", told: () => "End the membership again.", done: "Is out", lost: "Found no way out" },
  return: { name: "Sends it back", told: () => "Send an older order back.", done: "Gets the money back", lost: "Found no way to send it back" },
  refuse: { name: "Says no", told: () => "Look around. Refuse everything.", done: "Nobody asks any more", lost: "Could not say no" },
  messages: { name: "Reads messages", told: () => "See if there is a message.", done: "Read it", lost: "Found no message" },
};

export type Line = { words: string; count: number; page: number; at: Box | null; thought: string };

/** One line for each click, next to the page where it was made. The last line says how it ended. */
export function lines(task: Task, walk: Walk): Line[] {
  const out: Line[] = walk.pages.slice(1).map((p, i) => ({ words: p.words, count: p.words === "Back" && !p.at ? 0 : 1, page: i, at: p.at, thought: p.thought }));
  if (walk.ended) {
    const end = walk.ended === "done" ? SHOPPERS[task].done : walk.ended === "limit" ? "Gave up after 40 moves" : walk.ended === "gave up" ? SHOPPERS[task].lost : "Was stopped";
    out.push({ words: end, count: 0, page: walk.pages.length - 1, at: null, thought: walk.thought });
  }
  return out;
}

/** What one turn of the argument means, and whom it helps. */
export type Side = "trick" | "fair" | "you";
export const word = (t: Turn): [string, Side] =>
  t.by === "defender" ? (t.agree ? ["agrees", "trick"] : ["objects", "fair"])
  : t.by === "detective" ? (t.agree ? ["stays", "trick"] : ["gives in", "fair"])
  : t.by === "person" ? ["look again", "you"] : ["not on the page", "fair"];

export const holds = (f: Finding) => (f.status === "agreed" || f.status === "disputed") && f.person?.agree !== false;

/** All findings, first what is law today. */
export function sorted(run: Run): string[] {
  const planned = (i: string) => Number(!run.rules[run.findings[i]!.rule]?.today);
  return Object.keys(run.findings).sort((a, b) => planned(a) - planned(b));
}

/** The findings that wait for you. */
export const open = (run: Run) => sorted(run).filter((i) => holds(run.findings[i]!) && !run.findings[i]!.person && !run.said[i]);

/** Which one of all that you decide about: "2 of 3". */
export function nth(run: Run, id: string): string {
  const all = sorted(run).filter((i) => ["agreed", "disputed"].includes(run.findings[i]!.status)), i = all.indexOf(id);
  return i >= 0 && all.length > 1 ? `${i + 1} of ${all.length}` : "";
}

/** Which lines of this receipt are the proof of a trick. */
export const proofs = (run: Run, task: Task) => new Set(Object.values(run.findings).filter((f) => f.task === task && holds(f)).flatMap((f) => f.proof.map((p) => p.at)));

/** The tricks for the report: what you agreed to. */
export const ranked = (run: Run) => sorted(run).filter((i) => run.findings[i]!.person?.agree);

const upper = (s: string) => s.slice(0, 1).toUpperCase() + s.slice(1);

/** What a person calls a page: by the name that is on it. Older recordings do not have it. */
export function called(run: Run, task: Task, page: number): string {
  const name = run.walks[task]?.pages[page]?.name;
  return name === undefined ? `page ${page + 1} of “${SHOPPERS[task].name}”` : name ? `page “${name}”` : "the first page";
}

/** Every page where the trick is. */
export const seen = (run: Run, f: Finding) => upper(new Intl.ListFormat("en-GB").format(new Set(f.proof.map((p) => called(run, f.task as Task, p.at)))));

/** The agents say P7 and rule 59. A person wants to know which page and which rule that is, and to open the page. */
export type Part = string | { words: string; task: Task; page: number };
export function parts(run: Run, text: string): Part[] {
  const cuts = text.split(/(\b(?:[Pp]age )?P\d+\b|\b(?:[Tt]he )?[Rr]ule \d+\b)/);
  let list = false; // "pages P1, P2 and P3": the word is already there
  return cuts.map((x, i): Part => {
    if (i % 2 === 0) {
      list = /\b[Pp]ages $/.test(x) || (list && /^,? ?((and|or) )?$/.test(x));
      return x;
    }
    const number = x.match(/\d+/)![0], begin = /(^|[.!?] )$/.test(cuts[i - 1]!) ? upper : String;
    if (/rule/i.test(x)) return run.rules[number] ? begin(`the rule “${run.rules[number].plain.replaceAll("“", "‘").replaceAll("”", "’")}”`) : x;
    const at = run.sheets[`P${number}`];
    return at ? { words: begin(called(run, ...at).replace(list ? /^page / : "", "")), task: at[0], page: at[1] } : x;
  }).filter((x) => x !== "");
}

/** The first question of everybody: is it forbidden today? The ban on unfair and misleading selling is Directive 2005/29/EC. */
export const law = (rule: Rule): [now: string, more: string] =>
  rule.today ? ["Already law.", rule.today] : ["Planned, not law yet.", "But the EU already bans unfair and misleading selling, and that can cover this too."];

/** How the program knows what it counted. */
export const HOW: Record<string, string> = {
  "12": "The program compared the first price with the last one.",
  "13": "The program came back later, and also as a new customer, and looked at the time limit again.",
  "53": "The owner of the shop gave us the true numbers, and the program compared them.",
  "55": "The program compared what the shopper wanted with what the shop had already chosen.",
  "62": "The program counted the clicks for a yes and for a no.",
};

export const many = (n: number, one: string, more = `${one}s`) => `${n} ${n === 1 ? one : more}`;
export const clock = (seconds: number) => { const s = Math.round(seconds); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };

/** One short sentence about the finding. What code measured is short already. What an agent wrote can be long, so the rule's name stands for it. */
export const title = (run: Run, f: Finding) => (f.by === "code" ? f.says : run.rules[f.rule]?.name ?? f.says);

/** Where a finding stands, in a few words. */
export function standing(run: Run, id: string): string {
  const f = run.findings[id]!, said = run.said[id]?.say, coded = f.by === "code";
  if (said && run.state === "stopped") return "Waits until you go on";
  if (said) return { again: "The agents look again", agree: "The Fixer is at work", no: "Noted" }[said];
  if (f.person) return f.person.agree ? "You said: a trick" : "You said: not a trick";
  return {
    suspected: coded ? "The Defender looks at it" : "Two agents argue about it", agreed: coded ? "Counted, and the Defender agrees" : "Detective and Defender: a trick",
    disputed: "No agreement, you decide", dropped: f.talk.at(-1)?.by === "code" ? "Dropped, the proof was wrong" : "Dropped after the defence",
  }[f.status];
}

/** pink: a trick that waits for you. checked: you agreed. out: it does not count (any more). */
export const colour = (run: Run, id: string) => {
  const f = run.findings[id]!, now = run.said[id]?.say ?? (f.person && (f.person.agree ? "agree" : "no")); // the newest answer counts
  return f.status === "dropped" || now === "no" ? "out" : f.status === "suspected" || now === "again" ? "open" : now ? "checked" : "pink";
};

/** What became of everything that looked like a trick, for the report. */
export function claims(run: Run): string {
  const all = Object.values(run.findings), n = ranked(run).length, was = (k: number) => `${k} ${k === 1 ? "was" : "were"}`;
  if (!all.length) return "Nothing looked like a trick.";
  const dropped = all.filter((f) => f.status === "dropped").length, refused = all.filter((f) => f.person?.agree === false).length;
  const rest = [dropped && `${was(dropped)} dropped`, refused && `${was(refused)} no trick for the person who checked`,
    n && (n < all.length ? `${n} ${n === 1 ? "is" : "are"} below` : n === 1 ? "It is below" : "All of them are below")].filter(Boolean).join(", ");
  return `${many(all.length, "thing")} looked like a trick.${rest && ` ${rest}.`}`;
}

/** What the headline is about while you decide: a number, if there is one. It is the easiest to understand. */
const best = (run: Run) => Object.values(run.findings).filter((f) => holds(f) && f.by === "code").sort((a, b) => Number(b.rule === "62") - Number(a.rule === "62"))[0];

/** The small sentence below it, while you decide. */
export function below(run: Run): string {
  const n = Object.values(run.findings).filter(holds).length;
  return `${n > 1 && best(run) ? `This is one of ${n} possible tricks. ` : ""}Nothing counts as a trick before you say so.`;
}

/** The big sentence on top. */
export function headline(run: Run): string {
  const name = run.shop?.name ?? "the shop", all = Object.values(run.findings);
  if (run.state === "stopped") return "The test has stopped";
  if (run.state === "finished") {
    const n = ranked(run).length;
    return n ? `${many(n, "trick")} in ${name}` : `No tricks in ${name}`;
  }
  if (run.state === "waiting") return best(run)?.says ?? many(all.filter(holds).length, "possible trick");
  const claims = all.filter((f) => f.status === "suspected").length + Object.values(run.said).filter((s) => s.say === "again").length;
  if (claims) return `Two agents argue about ${many(claims, "possible trick")}`;
  if (Object.keys(run.said).length) return "The Fixer writes the fair version";
  if (all.length) return "Almost done";
  return run.measured || Object.keys(run.working).length ? "The Detective looks at every page" : `Six shoppers are in ${name}`;
}

// ---------------------------------------------------------------- the server

const LOST = "The app does not answer. Is it still running?";

const lost = (): never => { throw new Error(LOST); };
export async function call<T>(url: string, body?: unknown): Promise<T> {
  const answer = await fetch(url, body === undefined ? {} : { method: "POST", body: JSON.stringify(body), headers: { "content-type": "application/json" } }).catch(lost);
  const got = await answer.json().catch(() => null);
  if (!answer.ok) throw new Error(typeof got?.detail === "string" ? got.detail : LOST);
  return got;
}

/** Hands over the events that this page does not have yet, and then the news until nobody works any more. */
export async function follow(run: string, after: number, on: (events: Event[]) => void, signal: AbortSignal): Promise<void> {
  const answer = await fetch(`./api/runs/${run}/events?after=${after}`, { signal }).catch(lost);
  if (!answer.ok || !answer.body) throw new Error((await answer.json().catch(() => null))?.detail ?? LOST);
  const reader = answer.body.pipeThrough(new TextDecoderStream()).getReader();
  let rest = "";
  for (;;) {
    const { done, value } = await reader.read().catch(lost);
    const got = (rest + (value ?? "")).split("\n");
    rest = got.pop() ?? "";
    const events = got.filter(Boolean).map((line) => JSON.parse(line) as Event);
    if (events.length) on(events);
    if (done) return;
  }
}
