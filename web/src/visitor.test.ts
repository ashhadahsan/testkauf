import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";
import { empty, holds, open, ranked, step, type Event, type Run } from "./run.ts";
import { COMMANDS, EXAMPLES, RESULTS, clicks, decide, read, verdict, wait } from "./visitor.ts";

const raw = readFileSync("site/mug-club.jsonl", "utf8"), { events, fixes, usd } = read(raw);
const tell = (run: Run, more: Event[]) => more.reduce(step, run), end = tell(empty, events);

test("the recording ends where the visitor decides", () => {
  assert.equal(end.state, "waiting");
  assert.equal(open(end).length, 4);
  assert.ok(Object.values(end.findings).every((f) => holds(f) && !f.person && !f.fix));
  assert.deepEqual(Object.keys(fixes).sort(), Object.keys(end.findings).sort());
  assert.ok(usd > end.usd); // the fair versions cost something too
});

test("the recording is complete, and has nothing from the computer where it was made", () => {
  for (const [task, walk] of Object.entries(end.walks)) for (const p of walk.pages) {
    assert.ok(existsSync(`site/public/mug-club/${p.picture}`), p.picture);
    assert.notEqual(p.name, undefined, task);
  }
  assert.doesNotMatch(raw, /\/Users\/|\/home\/|"picture": "\//);
  for (const page of raw.match(/\bP\d+\b/g)!) assert.ok(end.sheets[page], page);
});

test("the replay is fast where nothing happens, and never out of order", () => {
  const waits = events.slice(1).map((e, i) => wait(events[i]!, e)), all = waits.reduce((a, b) => a + b, 0);
  assert.ok(waits.every((ms) => ms >= 0 && ms <= 2000));
  assert.ok(all > 20_000 && all < 45_000, String(all));
});

test("the visitor decides, can change it, and gets the fair version only for a trick", () => {
  const [first, ...rest] = open(end) as [string, ...string[]], at = "2027-01-01T10:00:00Z";
  let run = tell(end, decide(end, first, true, fixes, at));
  assert.deepEqual(ranked(run), [first]);
  assert.deepEqual(run.findings[first]!.fix, fixes[first]);
  assert.equal(run.state, "waiting");
  run = tell(run, decide(run, first, false, fixes, at));
  assert.deepEqual(ranked(run), []);
  assert.equal(run.findings[first]!.fix, undefined);
  for (const id of rest) run = tell(run, decide(run, id, true, fixes, at));
  assert.equal(run.state, "finished");
  assert.equal(ranked(run).length, 3);
});

test("the game says the truth about your clicks", () => {
  assert.equal(clicks(end, "join"), 2);
  assert.equal(clicks(end, "leave"), 9);
  assert.equal(verdict(9, 9), "You needed 9 clicks, the same as our AI shopper. There is no shorter way.");
  assert.equal(verdict(11, 9), "You needed 11 clicks. Our AI shopper needed 9, and there is no shorter way.");
});

test("every rule has an example, and its quotes are really in our shops", () => {
  assert.deepEqual(Object.keys(EXAMPLES).sort(), Object.keys(end.rules).sort());
  const shops = readFileSync("../shop/shop.js", "utf8") + readdirSync("../shop/shops").map((f) => readFileSync(`../shop/shops/${f}`, "utf8")).join("");
  for (const text of Object.values(EXAMPLES)) for (const [, quote] of text.matchAll(/“(.+?)[.!]?”/g)) assert.ok(shops.includes(quote!), quote);
});

test("the page and the README say the same", () => {
  const readme = readFileSync("../README.md", "utf8"), row = (name: string) => readme.split("\n").find((l) => l.startsWith(`| ${name}`))!.split("|").slice(2, 5).map((x) => x.trim());
  const sum = (...names: string[]) => [0, 1, 2].map((i) => String(names.flatMap((n) => row(n)[i]!.split(", ")).reduce((a, b) => a + Number(b), 0)));
  assert.deepEqual(RESULTS.map(([, ...cells]) => cells), [
    sum("Tricks found in the open shops, of 23", "Tricks found in the locked shops, of 7"), sum("Fair look-alikes accused, of 30", "Other wrong accusations"), row("Cost for one shop"), row("Time for one shop")]);
  assert.ok(readme.includes(COMMANDS));
});
