import assert from "node:assert/strict";
import { test } from "node:test";
import { below, claims, clock, colour, cut, empty, headline, law, lines, nth, open, parts, proofs, ranked, seen, sorted, standing, step, type Event, type Finding, type Run, word } from "./run.ts";

const shop = { number: "01", name: "Mug Club", line: "", product: "Blue mug", art: "mug", look: {} };
const rule = (code: boolean, today = "") => ({ name: "A name", plain: "Say it “once”", text: "", today, code });
const rules = { "12": rule(true, "Law today."), "57": rule(false), "62": rule(true) };
const start = { type: "start", at: "2026-12-25T10:00:00+00:00", shop, limit: 1, worker: "a", other: "b", rules };
const page = (task: string, n: number, words = "", at: number[] | null = null, more = {}) => ({ type: "page", task, picture: `${task}/0${n}.jpg`, words, at, seconds: n ? 2 : 0, thought: `page ${n}`, ...more });
const finding = (more: Partial<Finding> = {}): Finding => ({
  rule: "62", page: "P1", quote: "", says: "Joining takes 2 clicks. Leaving it takes 9.", by: "code", facts: [], strips: [], status: "suspected", talk: [], person: null,
  task: "leave", proof: [{ at: 0, box: null }, { at: 1, box: null }], ...more,
});
const tell = (run: Run, ...events: object[]) => events.reduce<Run>((r, e, i) => step(r, { t: run.t + i, ...e } as Event), run);

const walked = tell(empty, start, { type: "walk", task: "leave" }, page("leave", 0), page("leave", 1, "My account", [1, 2, 3, 4]), page("leave", 2, "Back"),
  page("leave", 3, "Leave", [5, 6, 7, 8]), { type: "walked", task: "leave", ended: "done", clicks: 2, thought: "I am out." });

test("a receipt has one line for each click, next to the page where it was made", () => {
  const got = lines("leave", walked.walks.leave!);
  assert.deepEqual(got.map((l) => [l.words, l.count, l.page, l.at]), [
    ["My account", 1, 0, [1, 2, 3, 4]], ["Back", 0, 1, null], ["Leave", 1, 2, [5, 6, 7, 8]], ["Is out", 0, 3, null]]);
  assert.equal(got[0]!.thought, "page 1"); // what the shopper thought on this page, before the click
  assert.equal(got[3]!.thought, "I am out.");
  assert.equal(headline(walked), "Six shoppers are in Mug Club");
});

test("whoever starts again gets a new receipt", () => {
  const again = tell(walked, { type: "walk", task: "leave" }, page("leave", 0));
  assert.equal(again.walks.leave!.pages.length, 1);
  assert.equal(again.walks.leave!.ended, "");
  assert.equal(lines("leave", again.walks.leave!).length, 0); // nothing clicked and not at the end yet
});

test("an argument is shown while it runs, and only once", () => {
  const talk = (by: string, agree: boolean) => ({ type: "talk", id: "F1", entry: { by, text: by, agree } });
  let run = tell(walked, { type: "finding", id: "F1", finding: finding() }, { type: "work", who: "defender", id: "F1" });
  assert.ok(run.working["defender F1"]);
  assert.equal(headline(run), "Two agents argue about 1 possible trick");
  run = tell(run, { type: "worked", who: "defender", id: "F1", seconds: 3 }, talk("defender", false));
  assert.ok(!run.working["defender F1"]);
  assert.equal(run.live.F1!.length, 1);
  const halted = tell(run, { type: "end", state: "stopped", text: "" }, { type: "work", who: "defender", id: "F1" }, talk("defender", false));
  assert.equal(halted.live.F1!.length, 1); // after a stop the argument starts from zero
  run = tell(run, { type: "finding", id: "F1", finding: finding({ status: "agreed", talk: [{ by: "defender", text: "", agree: true }] }) });
  assert.equal(run.live.F1, undefined);
  assert.deepEqual(open(run), ["F1"]);
  assert.deepEqual([...proofs(run, "leave")], [0, 1]);
});

test("your answer counts at once, and a second look opens it again", () => {
  let run = tell(walked, { type: "finding", id: "F1", finding: finding({ status: "agreed" }) }, { type: "end", state: "waiting", text: "" });
  assert.equal(run.state, "waiting");
  assert.equal(headline(run), "Joining takes 2 clicks. Leaving it takes 9.");
  const more = tell(run, ...["F2", "F3"].map((id) => ({ type: "finding", id, finding: finding({ rule: "57", by: "detective", status: "agreed" }) })), { type: "end", state: "waiting", text: "" });
  assert.equal(headline(more), "Joining takes 2 clicks. Leaving it takes 9.");
  assert.equal(below(more), "This is one of 3 possible tricks. Nothing counts as a trick before you say so.");
  assert.equal(below(run), "Nothing counts as a trick before you say so.");
  const gone = tell(more, { type: "finding", id: "F4", finding: finding({ rule: "58", by: "detective", status: "dropped" }) }, { type: "end", state: "waiting", text: "" });
  assert.equal(below(gone), below(more)); // what the agents dropped is not counted
  const first = tell(more, { type: "finding", id: "F1", finding: finding({ status: "dropped" }) }, { type: "end", state: "waiting", text: "" });
  assert.equal(headline(first), "2 possible tricks"); // no number to begin with
  assert.equal(below(first), "Nothing counts as a trick before you say so.");
  run = tell(run, { type: "said", id: "F1", say: "again", note: "Look." });
  assert.deepEqual([open(run), run.state], [[], "running"]);
  run = tell(run, { type: "finding", id: "F1", finding: finding({ status: "disputed" }) }, { type: "end", state: "waiting", text: "" });
  assert.deepEqual(open(run), ["F1"]);
  run = tell(run, { type: "said", id: "F1", say: "no", note: "" }, { type: "finding", id: "F1", finding: finding({ status: "disputed", person: { agree: false, at: "" } }) },
    { type: "end", state: "finished", text: "" });
  assert.deepEqual([open(run), [...proofs(run, "leave")], headline(run)], [[], [], "No tricks in Mug Club"]);
});

test("what is law today comes first in the report, and only what you agreed to", () => {
  const yes = { agree: true, at: "" };
  const run = tell(walked, { type: "finding", id: "F1", finding: finding({ status: "agreed", person: yes }) },
    { type: "finding", id: "F2", finding: finding({ rule: "57", status: "agreed", person: { agree: false, at: "" } }) },
    { type: "finding", id: "F3", finding: finding({ rule: "12", status: "disputed", person: yes }) }, { type: "end", state: "finished", text: "" });
  assert.deepEqual(ranked(run), ["F3", "F1"]);
  assert.deepEqual(sorted(run), ["F3", "F1", "F2"]); // the same order everywhere
  assert.deepEqual(open(run), []); // what you answered does not wait for you any more
  assert.equal(headline(run), "2 tricks in Mug Club");
});

test("a new answer takes the old one and its fair version away", () => {
  const old = finding({ status: "agreed", person: { agree: true, at: "" }, fix: { do: "Say 140.", words: "", check: [] } });
  const run = tell(walked, { type: "finding", id: "F1", finding: old }, { type: "said", id: "F1", say: "agree", note: "" });
  assert.equal(run.findings.F1!.fix, undefined); // nobody copies the old words while the Fixer writes new ones
  assert.deepEqual([ranked(run), run.findings.F1!.says], [[], old.says]); // it comes back into the report when the work is done
});

test("a page that lost the connection knows how much it has", () => {
  assert.equal(walked.count, 7);
  assert.deepEqual([clock(0), clock(9.6), clock(75)], ["0:00", "0:10", "1:15"]);
});

test("each turn of the argument has a word and a side", () => {
  const said = (by: "defender" | "detective" | "code" | "person", agree: boolean) => word({ by, text: "", agree });
  assert.deepEqual(said("defender", true), ["agrees", "trick"]);
  assert.deepEqual(said("defender", false), ["objects", "fair"]);
  assert.deepEqual(said("detective", true), ["stays", "trick"]);
  assert.deepEqual(said("detective", false), ["gives in", "fair"]);
  assert.deepEqual(said("code", false), ["not on the page", "fair"]);
  assert.deepEqual(said("person", false), ["look again", "you"]);
});

const read = (run: Run) => (text: string) => parts(run, text).map((x) => (typeof x === "string" ? x : `[${x.words}|${x.task}-${x.page}]`)).join("");

test("the agents say P7, and the page says it with the name that is on it", () => {
  const named = tell(empty, start, { type: "walk", task: "buy" }, page("buy", 0, "", null, { name: "" }), page("buy", 1, "Mug", null, { name: "Blue mug" }), page("buy", 2, "Add", null, { name: "Your basket" }),
    { type: "sheets", at: { P1: ["buy", 0], P2: ["buy", 1], P3: ["buy", 2] } });
  const say = read(named);
  assert.equal(say("On page P3, add a button."), "On [page “Your basket”|buy-2], add a button.");
  assert.equal(say("P2 is small. Page P1 is not, like P1."), "[Page “Blue mug”|buy-1] is small. [The first page|buy-0] is not, like [the first page|buy-0].");
  assert.equal(say("Remove it from pages P1, P2, and P3."), "Remove it from pages [the first page|buy-0], [“Blue mug”|buy-1], and [“Your basket”|buy-2].");
  assert.equal(say("Pages P2 and P3 ask. Then P2 asks again."), "Pages [“Blue mug”|buy-1] and [“Your basket”|buy-2] ask. Then [page “Blue mug”|buy-1] asks again.");
  const at = (...all: number[]) => seen(named, finding({ task: "buy", proof: all.map((i) => ({ at: i, box: null })) }));
  assert.deepEqual([at(2), at(0, 1, 2), at(1, 1, 2)], ["Page “Your basket”", "The first page, page “Blue mug” and page “Your basket”", "Page “Blue mug” and page “Your basket”"]);
});

test("nobody has to know what rule 57 is", () => {
  const say = read(walked);
  assert.equal(say("This breaks Rule 57."), "This breaks the rule “Say it ‘once’”.");
  assert.equal(say("Rule 57 is clear. The rule 57 too, and rule 99 is not ours."), "The rule “Say it ‘once’” is clear. The rule “Say it ‘once’” too, and rule 99 is not ours.");
  assert.deepEqual(law(rule(true, "The EU bans it.")), ["Already law.", "The EU bans it."]);
  assert.match(law(rule(false)).join(" "), /^Planned, not law yet\. .*can cover this too\.$/);
});

test("an older recording has no names, so the page says where it is", () => {
  const run = tell(walked, { type: "sheets", at: { P1: ["buy", 0], P7: ["leave", 1] } });
  assert.equal(read(run)("On page P7, add a button."), "On [page 2 of “Leaves the club”|leave-1], add a button.");
  assert.equal(read(run)("P7 is small. Page P1 is not, like P1."), "[Page 2 of “Leaves the club”|leave-1] is small. [Page 1 of “Buys one”|buy-0] is not, like [page 1 of “Buys one”|buy-0].");
  assert.equal(read(run)("P99 and MP3 stay, and so does this."), "P99 and MP3 stay, and so does this.");
  assert.equal(parts(empty, "P7").join(""), "P7"); // an older recording does not know its pages
});

test("when the app was closed in the middle, nobody works any more, and a finished test stays as it is", () => {
  const busy = tell(walked, { type: "work", who: "detective" }, { type: "talk", id: "F1", entry: { by: "defender", text: "x", agree: false } });
  const closed = cut(busy);
  assert.deepEqual([closed.state, closed.working, closed.live], ["stopped", {}, {}]);
  assert.match(closed.text, /was closed in the middle/);
  assert.equal(closed.walks, busy.walks); // everything that was finished is still there
  const done = tell(busy, { type: "end", state: "done", text: "" });
  assert.equal(cut(done), done);
});

test("the report says what became of every claim", () => {
  const yes = { agree: true, at: "" }, no = { agree: false, at: "" };
  const say = (...all: Partial<Finding>[]) => claims(tell(walked, ...all.map((f, i) => ({ type: "finding", id: `F${i}`, finding: finding(f) }))));
  assert.equal(say(), "Nothing looked like a trick.");
  assert.equal(say({}, {}), "2 things looked like a trick."); // nobody has answered yet
  assert.equal(say({ person: yes }), "1 thing looked like a trick. It is below.");
  assert.equal(say({ person: yes }, { person: yes }), "2 things looked like a trick. All of them are below.");
  assert.equal(say({ person: yes }, { person: no }, { status: "dropped" }, { status: "dropped" }),
    "4 things looked like a trick. 2 were dropped, 1 was no trick for the person who checked, 1 is below.");
});

test("where a finding stands, in a few words", () => {
  const say = (f: Partial<Finding>, said?: string, state = "waiting") => {
    const run = tell(walked, { type: "finding", id: "F1", finding: finding(f) }, ...(said ? [{ type: "said", id: "F1", say: said, note: "" }] : []), { type: "end", state, text: "" });
    return standing(run, "F1");
  };
  const ai = { by: "detective" as const };
  assert.deepEqual([say({ ...ai }), say({})], ["Two agents argue about it", "The Defender looks at it"]); // nobody argues with a number
  assert.deepEqual([say({ ...ai, status: "agreed" }), say({ status: "agreed" })], ["Detective and Defender: a trick", "Counted, and the Defender agrees"]);
  assert.equal(say({ status: "disputed" }), "No agreement, you decide");
  assert.equal(say({ ...ai, status: "dropped" }), "Dropped after the defence");
  assert.equal(say({ ...ai, status: "dropped", talk: [{ by: "code", text: "" }] }), "Dropped, the proof was wrong");
  assert.deepEqual([say({ person: { agree: true, at: "" } }), say({ person: { agree: false, at: "" } })], ["You said: a trick", "You said: not a trick"]);
  assert.deepEqual([say({}, "again"), say({}, "agree"), say({}, "no"), say({}, "agree", "stopped")], ["The agents look again", "The Fixer is at work", "Noted", "Waits until you go on"]);
});

test("you see how many wait for you, first what is law today, and you can change your answer", () => {
  const wait = { type: "end", state: "waiting", text: "" }, ai = { by: "detective" as const, status: "agreed" as const };
  let run = tell(walked, { type: "finding", id: "F1", finding: finding({ ...ai, rule: "57" }) }, { type: "finding", id: "F2", finding: finding({ ...ai, status: "dropped" }) },
    { type: "finding", id: "F3", finding: finding({ status: "disputed", rule: "12" }) }, wait);
  assert.deepEqual(open(run), ["F3", "F1"]);
  assert.deepEqual(["F3", "F1", "F2"].map((id) => nth(run, id)), ["1 of 2", "2 of 2", ""]);
  run = tell(run, { type: "said", id: "F1", say: "no", note: "" }, { type: "finding", id: "F1", finding: finding({ ...ai, rule: "57", person: { agree: false, at: "" } }) }, wait);
  assert.deepEqual([colour(run, "F1"), open(run), nth(run, "F1")], ["out", ["F3"], "2 of 2"]);
  run = tell(run, { type: "said", id: "F1", say: "agree", note: "" });
  assert.deepEqual([colour(run, "F1"), standing(run, "F1")], ["checked", "The Fixer is at work"]); // the new answer counts at once
  const one = tell(walked, { type: "finding", id: "F1", finding: finding(ai) }, wait);
  assert.equal(nth(one, "F1"), ""); // "1 of 1" helps nobody
});
