export const meta = {
  name: 'si-storytelling',
  description: 'Storytelling Intelligence: story text -> playable Unreal Engine RPG story (10 steps, one skill each)',
  whenToUse: 'The user wants a story text turned into a playable 3D RPG story with the SI pipeline. args: {story_dir, id, title, text | text_file, player, tier: "pc"|"mobile", mode: "auto"|"step", until, feedback, qa_rounds, package}',
  phases: [
    { title: 'Intake', detail: 'step 1: workspace, review mode, quality tier' },
    { title: 'Story review', detail: 'step 2: scene and character settings (design.md)' },
    { title: 'Script', detail: 'step 3: the script (story.json), checked and reviewed' },
    { title: 'Assets', detail: 'steps 5 + 6: one agent per scene and per character (Blender only)' },
    { title: 'Build', detail: 'steps 4 + 7 + 8: voices, music, import, level, beats table' },
    { title: 'Playtest', detail: 'step 9: automatic playtest, review, fix, repeat' },
    { title: 'Package', detail: 'step 10: standalone project, release build, self-test' },
  ],
}

// ---------------------------------------------------------------------------------------------------------------------
// Storytelling Intelligence — the whole pipeline as one workflow.
//
// Every step is done by an agent that first reads the skill of that step (pipeline/skills/si-NN-*/SKILL.md) and then
// uses the deterministic tools (pipeline/tools/si.py). What runs side by side and what must wait is decided here:
//   * scenes and characters are modelled side by side (headless Blender, one process each);
//   * everything that talks to the Unreal editor runs one at a time (there is one editor);
//   * the playtest is judged by an agent that did not write the story, and fixed by another one.
//
// args
//   story_dir   "stories/<id>"                         (required)
//   id, title   story id (lower-case latin) and title  (required for a new story)
//   text | text_file   the story text, or a path to it (required for a new story)
//   player      who the player plays, if the text does not say so
//   tier        "pc" (default) | "mobile"              quality tier chosen by the user in step 1
//   mode        "auto" (default) | "step"              review mode chosen by the user in step 1
//   until       step mode: the last step to run in this call (2, 3, 6, 9 or 10). The workflow stops there and returns what
//               the user should look at; call it again with resumeFromRunId and a higher `until` to go on.
//   feedback    {"2": "...", "3": "...", "6": "...", "9": "..."}   what the user said at a review stop
//   qa_rounds   how many playtest / fix rounds at most (default 3)
//   package     false = stop after the playtest (default true)
// ---------------------------------------------------------------------------------------------------------------------

const A = args || {}
if (!A.story_dir) throw new Error('args.story_dir is required, e.g. {story_dir: "stories/naiwa", id: "naiwa", title: "...", text_file: "..."}')
const DIR = String(A.story_dir).replace(/\\/g, '/').replace(/\/$/, '')
const TIER = A.tier === 'mobile' ? 'mobile' : 'pc'
const MODE = A.mode === 'step' ? 'step' : 'auto'
const UNTIL = MODE === 'step' ? Number(A.until || 2) : 10
const FB = A.feedback || {}
const QA_ROUNDS = Math.max(1, Number(A.qa_rounds || 3))
const SI = 'python -X utf8 pipeline/tools/si.py'

const HEAD = [
  'You are one step of the Storytelling Intelligence (SI) pipeline, which turns a story text into a playable Unreal Engine RPG story.',
  'Work in the SI root directory (the one that contains pipeline/ and stories/). Story workspace: ' + DIR + '. Quality tier: ' + TIER + '. Review mode: ' + MODE + '.',
  'Before anything else read the skill file named in your task and follow it: it lists the inputs, the commands, the acceptance check and the known pitfalls.',
  'Reference docs are in pipeline/docs/ (script-format.md, scene-kit.md, staging-rules.md, template.md, params.md, tools.md).',
  'Rules for every step: look at every picture a tool produces before you call the step done; never report success that a command did not show;',
  'text meant for the user (design.md, notes, questions) is written in Chinese; do not touch files outside ' + DIR + ' unless the skill says so.',
].join('\n')

const skill = (name) => 'Skill to read first: pipeline/skills/' + name + '/SKILL.md'
const fb = (n) => (FB[n] ? '\n\nThe user reviewed the previous result of this step and said (apply it):\n' + FB[n] : '')

function stop(step, review) {
  // step mode: hand the result of this step to the user; the main session shows it, collects remarks and resumes
  return { stopped_after: step, mode: MODE, story_dir: DIR, review, next: 'show this to the user; then run again with resumeFromRunId, a higher `until`, and feedback: {"' + step + '": "<what the user said>"} if anything should change' }
}

// ---------------------------------------------------------------------------------------------------------------------
phase('Intake')
const INTAKE = {
  type: 'object',
  properties: {
    ok: { type: 'boolean' },
    player: { type: 'string', description: 'id or name of the character the player plays; empty if the story does not say' },
    question: { type: 'string', description: 'what must be asked of the user before the pipeline can go on; empty if nothing' },
    notes: { type: 'string' },
  },
  required: ['ok', 'player', 'question'],
}
const intake = await agent(
  HEAD + '\n\n' + skill('si-01-intake') + '\n\nTask (step 1): make sure the workspace exists and is complete.\n' +
    'Inputs: id = ' + JSON.stringify(A.id || '') + ', title = ' + JSON.stringify(A.title || '') + ', player = ' + JSON.stringify(A.player || '') + ', tier = ' + TIER + ', mode = ' + MODE + '.\n' +
    (A.text_file ? 'The story text is in the file ' + A.text_file + '.\n' : '') +
    (A.text ? 'The story text:\n<story>\n' + A.text + '\n</story>\n' : '') +
    'If ' + DIR + '/story.txt already exists, keep it and only verify settings.json. Otherwise create the workspace with `' + SI + ' new`.\n' +
    'The story must say who the player plays. If neither the text nor the inputs say so, do not guess: return ok=false and the question for the user.',
  { label: 'step 1 intake', schema: INTAKE })
if (!intake || !intake.ok) return { stopped_after: 1, story_dir: DIR, question: intake ? intake.question : 'step 1 did not finish', notes: intake && intake.notes }

// ---------------------------------------------------------------------------------------------------------------------
phase('Story review')
const DESIGN = {
  type: 'object',
  properties: {
    scenes: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, name: { type: 'string' }, summary: { type: 'string' } }, required: ['id', 'name', 'summary'] } },
    characters: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, name: { type: 'string' }, model: { type: 'string', description: 'character spec name, or a built-in model (npc_basic, mannequin_manny, mannequin_quinn)' }, source: { type: 'string', description: 'library model to download, e.g. kaykit/Mage; empty for built-in models' }, role: { type: 'string' } }, required: ['id', 'name', 'model', 'role'] } },
    interactions: { type: 'array', items: { type: 'string' }, description: 'the interactions and puzzles planned between the dialogues' },
    decisions: { type: 'array', items: { type: 'string' }, description: 'choices the AI made on its own (adaptation, fallbacks)' },
    questions: { type: 'array', items: { type: 'string' }, description: 'what the user should decide; in auto mode decide yourself and list it under decisions instead' },
  },
  required: ['scenes', 'characters', 'interactions', 'decisions', 'questions'],
}
let design = await agent(
  HEAD + '\n\n' + skill('si-02-story-review') + '\n\nTask (step 2): review the story text and write ' + DIR + '/design.md: scene settings, character settings, the ' +
    'interactions and puzzles that keep it from being a slide show, the moods, and what was adapted and why. ' +
    (MODE === 'auto' ? 'Review mode is auto: decide open questions yourself and record them under “决定”.' : 'Review mode is step: list what the user should decide as questions.') + fb('2'),
  { label: 'step 2 story review', schema: DESIGN })
if (!design) return { stopped_after: 1, story_dir: DIR, error: 'the story review did not finish' }
if (MODE === 'step' && UNTIL <= 2) return stop(2, { file: DIR + '/design.md', design })

// ---------------------------------------------------------------------------------------------------------------------
phase('Script')
const SCRIPT = {
  type: 'object',
  properties: {
    ok: { type: 'boolean', description: 'true only if `si.py check` printed OK' },
    beats: { type: 'number' }, lines: { type: 'number' }, interactive: { type: 'number' }, minutes: { type: 'number' },
    check_output: { type: 'string', description: 'the last lines of `si.py check`' },
    notes: { type: 'string' },
  },
  required: ['ok', 'check_output'],
}
const REVIEW = {
  type: 'object',
  properties: {
    issues: { type: 'array', items: { type: 'object', properties: { where: { type: 'string' }, problem: { type: 'string' }, suggestion: { type: 'string' }, severity: { type: 'string', enum: ['major', 'minor'] } }, required: ['where', 'problem', 'suggestion', 'severity'] } },
    verdict: { type: 'string' },
  },
  required: ['issues', 'verdict'],
}
let script = await agent(
  HEAD + '\n\n' + skill('si-03-script') + '\n\nTask (step 3): write the script ' + DIR + '/story.json from story.txt and design.md: marks, composition, camera moves, basic actions, ' +
    'lines, interactions, lighting. Scenes do not exist yet: name the marks and camera marks you need (the modelling step will create exactly those). ' +
    'Run `' + SI + ' check ' + DIR + '` and fix the script until it prints OK (errors about marks that do not exist yet are expected at this point and are the only ones allowed to remain; say so in notes).' + fb('3'),
  { label: 'step 3 script', schema: SCRIPT })
// a second pair of eyes that did not write it: is it the story the user gave us, and is it a game rather than a slide show?
const critique = await agent(
  HEAD + '\n\nTask: you are the script editor. Do not edit any file. Read ' + DIR + '/story.txt, design.md and story.json, and pipeline/docs/staging-rules.md.\n' +
    'Judge only what a tool cannot: (1) fidelity: does the script tell the story the user gave (for a classic text: is every original sentence there, and nothing invented that contradicts it)? ' +
    '(2) play: is every interaction something the player would want to do, placed where the story needs it, with a clear objective, and are the puzzle clues shown before the puzzle? ' +
    '(3) staging: shot variety, the first shot of every scene, the punch lines; (4) only basic actions (walk, run, turn, the listed gestures and expressions). ' +
    'Return concrete issues with the beat they are at. An empty list is a fine answer.',
  { label: 'step 3 script editor', schema: REVIEW })
const majors = critique ? critique.issues.filter((i) => i.severity === 'major') : []
if (majors.length) {
  script = await agent(
    HEAD + '\n\n' + skill('si-03-script') + '\n\nTask (step 3, revision): the script editor found these problems in ' + DIR + '/story.json. Fix each one (or say in notes why it stays), then run `' +
      SI + ' check ' + DIR + '` until it prints OK.\n' + JSON.stringify(majors, null, 1),
    { label: 'step 3 script revision', schema: SCRIPT }) || script
}
if (MODE === 'step' && UNTIL <= 3) return stop(3, { file: DIR + '/story.json', script, editor: critique })

// ---------------------------------------------------------------------------------------------------------------------
phase('Assets')
// the downloads first, one after the other (two agents fetching the same pack would trip over each other)
const sources = Array.from(new Set(design.characters.map((c) => c.source).filter(Boolean)))
if (sources.length) {
  await agent(
    HEAD + '\n\n' + skill('si-06-characters') + '\n\nTask (step 6, downloads only): fetch these library models, one command each: ' +
      sources.map((s) => '`' + SI + ' fetch ' + s + '`').join(', ') + '. If one cannot be downloaded, say which; the character step will fall back to the template NPC.',
    { label: 'step 6 fetch models', phase: 'Assets' })
}
const ASSET = {
  type: 'object',
  properties: {
    id: { type: 'string' }, ok: { type: 'boolean' }, triangles: { type: 'number' },
    route: { type: 'string', description: 'scenes: generated-3d | image-to-3d | blender-script; characters: library | ai-generated | template-npc' },
    pictures: { type: 'array', items: { type: 'string' }, description: 'preview pictures worth showing to the user' },
    notes: { type: 'string' },
  },
  required: ['id', 'ok'],
}
const custom = design.characters.filter((c) => ['npc_basic', 'mannequin_manny', 'mannequin_quinn'].indexOf(c.model) < 0)
const models = Array.from(new Set(custom.map((c) => c.model)))
const jobs = design.scenes.map((s) => () => agent(
  HEAD + '\n\n' + skill('si-05-scenes') + '\n\nTask (step 5): model the scene `' + s.id + '` (' + s.name + '): ' + s.summary + '\n' +
    'Write ' + DIR + '/scenes/' + s.id + '.py with the scene kit (pipeline/docs/scene-kit.md); it must create every mark, camera mark, prop, lamp and text that story.json uses in this scene. ' +
    'Run `' + SI + ' scenes ' + DIR + ' --only ' + s.id + ' --no-import` (Blender only; do NOT import into Unreal, another step does that) and look at the preview pictures and at every cam_*.png: ' +
    'subjects inside the letterbox bars, nothing blocking, marks reachable. Repeat until it is right. Stay inside the triangle budget of the tier.' + fb('6'),
  { label: 'step 5 scene ' + s.id, phase: 'Assets', schema: ASSET }))
  .concat(models.map((m) => () => agent(
    HEAD + '\n\n' + skill('si-06-characters') + '\n\nTask (step 6): make the character model `' + m + '` for ' +
      custom.filter((c) => c.model === m).map((c) => c.name + ' (' + c.role + ')').join(', ') + '. Write ' + DIR + '/characters/' + m + '.json (source model, height, parts to drop, recolour, costume parts), ' +
      'run `' + SI + ' chars ' + DIR + ' --only ' + m + ' --no-import` (Blender only: clean-up, re-bind to the standard skeleton, triangle reduction) and look at the preview pictures. ' +
      'Repeat until the character is recognisable and inside the triangle range of the tier.' + fb('6'),
    { label: 'step 6 character ' + m, phase: 'Assets', schema: ASSET })))
const assets = (await parallel(jobs)).filter(Boolean)        // a barrier: the build needs all of them
const failed = assets.filter((a) => !a.ok)
if (failed.length) log('assets that did not finish: ' + failed.map((a) => a.id).join(', '))
if (assets.length < jobs.length) log((jobs.length - assets.length) + ' asset agent(s) returned nothing; the build step will report what is missing')
if (MODE === 'step' && UNTIL <= 6) return stop(6, { assets, pictures: assets.flatMap((a) => a.pictures || []) })

// ---------------------------------------------------------------------------------------------------------------------
phase('Build')
const BUILD = {
  type: 'object',
  properties: {
    ok: { type: 'boolean', description: 'true only if `si.py build` exited with 0' },
    beats: { type: 'number' }, actors: { type: 'number' },
    warnings: { type: 'array', items: { type: 'string' } },
    notes: { type: 'string' },
  },
  required: ['ok', 'warnings'],
}
const build = await agent(
  HEAD + '\n\n' + skill('si-04-audio') + '\n' + skill('si-07-level') + '\n' + skill('si-08-logic') + '\n\nTask (steps 4, 7, 8): you are the only agent that talks to the Unreal editor now.\n' +
    '1. `' + SI + ' check ' + DIR + '` must print OK now that the scenes exist: fix mark / camera / prop names that differ between story.json and the scene layouts (change the script or the scene script, whichever is wrong).\n' +
    '2. `' + SI + ' build ' + DIR + '`: voices for every character and the narrator, background music, import of characters and scenes, the level (lighting, sky, nav mesh) and the beats table.\n' +
    '3. Read the whole output. Every WARN is either fixed or explained in your answer (a mark that cannot be walked to, a missing glyph, a voice that failed, a scene over budget).\n' +
    'Logic stays data (the beats table) and Blueprint; no C++. Lettering in the scene is Text 3D; the UI is the template’s.',
  { label: 'steps 4+7+8 build', schema: BUILD })
if (!build || !build.ok) return { stopped_after: 6, story_dir: DIR, error: 'the build did not succeed', build }

// ---------------------------------------------------------------------------------------------------------------------
phase('Playtest')
const QA = {
  type: 'object',
  properties: {
    finished: { type: 'boolean', description: 'the story played from the first beat to End' },
    warnings: { type: 'number', description: 'SI_WARN lines of the run' },
    findings: { type: 'array', items: { type: 'object', properties: {
      frame: { type: 'string', description: 'screenshot file or beat id' },
      problem: { type: 'string' },
      fix: { type: 'string', description: 'what to change, as concretely as possible (file, mark, number)' },
      where: { type: 'string', enum: ['script', 'scene', 'character', 'template', 'unknown'] },
      severity: { type: 'string', enum: ['major', 'minor'] },
    }, required: ['frame', 'problem', 'fix', 'where', 'severity'] } },
    good: { type: 'array', items: { type: 'string' }, description: 'what works and must not be broken by a fix' },
  },
  required: ['finished', 'warnings', 'findings'],
}
const FIX = {
  type: 'object',
  properties: { rebuilt: { type: 'boolean' }, fixed: { type: 'array', items: { type: 'string' } }, left: { type: 'array', items: { type: 'string' } } },
  required: ['rebuilt', 'fixed', 'left'],
}
let qa = null
let open = []
for (let round = 1; round <= QA_ROUNDS; round++) {
  // a fresh pair of eyes each round: the reviewer never edits, so it has nothing to defend
  qa = await agent(
    HEAD + '\n\n' + skill('si-09-qa') + '\n\nTask (step 9, playtest round ' + round + '): do not edit any file. Run `' + SI + ' qa ' + DIR + ' --speed 2 --timeout 900` (the game plays itself in the editor and a ' +
      'screenshot is taken at every beat). Then open EVERY contact sheet in ' + DIR + '/qa/editor/ (_sheet*.png) and single frames where a sheet is not clear enough, and judge them against ' +
      'pipeline/docs/staging-rules.md: subject in frame and between the letterbox bars, in focus, not blocked, not too dark, heads not cut, text readable and not mirrored, characters where the story ' +
      'says they are, no character stuck or sunk, UI readable, puzzles solvable, the last frame is the ending screen. Report the SI_WARN lines of the log too.' +
      (round > 1 ? '\nThis is a re-test after fixes: check the earlier problems first, then everything else again.\nEarlier problems:\n' + JSON.stringify(open, null, 1) : '') + fb('9'),
    { label: 'step 9 playtest ' + round, schema: QA })
  if (!qa) { log('playtest round ' + round + ' returned nothing'); break }
  open = qa.findings.filter((f) => f.severity === 'major')
  log('playtest ' + round + ': finished=' + qa.finished + ', warnings=' + qa.warnings + ', major=' + open.length + ', minor=' + (qa.findings.length - open.length))
  if (qa.finished && qa.warnings === 0 && open.length === 0) break
  if (round === QA_ROUNDS) { log('stopping after ' + QA_ROUNDS + ' rounds with ' + open.length + ' major finding(s) left: they are in the result'); break }
  const fixed = await agent(
    HEAD + '\n\n' + skill('si-09-qa') + '\n' + skill('si-03-script') + '\n' + skill('si-05-scenes') + '\n\nTask (step 9, fixes after playtest round ' + round + '): fix these findings in the script, the scene ' +
      'scripts or the character specs (never by editing generated files or the level by hand; a problem of the template itself is reported under `left`, not patched in the story). ' +
      'Check framing changes on the cam_*.png previews first (`' + SI + ' scenes ' + DIR + ' --only <scene> --no-import`), then `' + SI + ' check ' + DIR + '` and `' + SI + ' build ' + DIR + '`.\n' +
      'Do not break what works: ' + JSON.stringify(qa.good || []) + '\nFindings:\n' + JSON.stringify(qa.finished ? open : qa.findings, null, 1) +
      (qa.finished ? '' : '\nThe run did NOT reach the end: find the beat it stopped at in ' + DIR + '/qa/editor/qa_report.json and fix that first.'),
    { label: 'step 9 fixes ' + round, schema: FIX })
  if (!fixed || !fixed.rebuilt) { log('the fixes of round ' + round + ' were not rebuilt; stopping the loop'); break }
}
const playable = !!(qa && qa.finished)
if (MODE === 'step' && UNTIL <= 9) return stop(9, { sheets: DIR + '/qa/editor/_sheet*.png', report: DIR + '/qa/editor/qa_report.json', qa, how_to_play: 'open the level of the story in the editor and press Play' })
if (!playable || A.package === false) return { story_dir: DIR, playable, design, script, assets, build, qa, open_findings: open, packaged: false }

// ---------------------------------------------------------------------------------------------------------------------
phase('Package')
const PACK = {
  type: 'object',
  properties: {
    ok: { type: 'boolean', description: 'true only if the packaged game played itself to the end' },
    exe: { type: 'string' }, size_mb: { type: 'number' },
    selftest: { type: 'string', description: 'the result line of `si.py selftest`' },
    notes: { type: 'string' },
  },
  required: ['ok', 'selftest'],
}
const pack = await agent(
  HEAD + '\n\n' + skill('si-10-package') + '\n\nTask (step 10): `' + SI + ' export ' + DIR + '`, `' + SI + ' package ' + DIR + '` (a first cook takes tens of minutes: run it in the background and wait for it), ' +
    'then `' + SI + ' selftest ' + DIR + '`: the release build plays itself from the title screen to the ending; look at its screenshots as in step 9. ' +
    'Report the path of the exe and the size of the package. The package contains no source and no editor content.',
  { label: 'step 10 package', schema: PACK })

return { story_dir: DIR, playable, design, script, assets, build, qa, open_findings: open, packaged: !!(pack && pack.ok), pack,
  next: 'ask the user to play the release build and collect feedback (step 9, second half); feed it back with feedback: {"9": "..."}' }
