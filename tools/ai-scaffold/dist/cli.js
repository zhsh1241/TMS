#!/usr/bin/env node
const fs = require('fs');
const path = require('path');
const cp = require('child_process');

const repoRoot = path.resolve(__dirname, '..', '..', '..');

function fail(message) {
  throw new Error(message);
}

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function readText(file) {
  return fs.readFileSync(file, 'utf8');
}

function writeText(file, text) {
  ensureDir(path.dirname(file));
  fs.writeFileSync(file, text.replace(/\r?\n/g, '\n'), 'utf8');
}

function exists(file) {
  return fs.existsSync(file);
}

function resolveRepoPath(input) {
  return path.isAbsolute(input) ? input : path.join(repoRoot, input);
}

function toPosix(file) {
  return file.split(path.sep).join('/');
}

function takeFlag(args, flag) {
  const index = args.indexOf(flag);
  if (index >= 0) {
    args.splice(index, 1);
    return true;
  }
  return false;
}

function takeOption(args, option) {
  const index = args.indexOf(option);
  if (index < 0) return undefined;
  const value = args[index + 1];
  if (!value || value.startsWith('--')) {
    fail(`Missing value for ${option}`);
  }
  args.splice(index, 2);
  return value;
}

function assertNoExtraArgs(args) {
  if (args.length > 0) {
    fail(`Unexpected arguments: ${args.join(' ')}`);
  }
}

function runChecked(command, commandArgs, cwd = repoRoot) {
  const result = cp.spawnSync(command, commandArgs, {
    cwd,
    stdio: 'inherit',
    shell: process.platform === 'win32',
    encoding: 'utf8',
  });
  if (result.status !== 0) {
    fail(`Command failed: ${command} ${commandArgs.join(' ')}`);
  }
}

function runCapture(command, commandArgs, cwd = repoRoot) {
  return cp.spawnSync(command, commandArgs, {
    cwd,
    stdio: 'pipe',
    shell: process.platform === 'win32',
    encoding: 'utf8',
  });
}

function readFrontmatter(file) {
  if (!exists(file)) return {};
  const text = readText(file);
  const match = /^---\n([\s\S]*?)\n---\n?/u.exec(text);
  if (!match) return {};
  const data = {};
  for (const line of match[1].split(/\n/u)) {
    const idx = line.indexOf(':');
    if (idx < 0) continue;
    const key = line.slice(0, idx).trim();
    const value = line.slice(idx + 1).trim();
    data[key] = value;
  }
  return data;
}

function requirePlanSections(planFile) {
  const text = readText(planFile);
  const required = ['## Intent', '## Scope', '## Decision Boundaries', '## Exception Scenarios'];
  const missing = required.filter((item) => !text.includes(item));
  if (missing.length > 0) {
    fail(`Plan missing required sections in ${toPosix(path.relative(repoRoot, planFile))}: ${missing.join(', ')}`);
  }
}

function getFeatureName(featureDir) {
  const name = path.basename(featureDir);
  const match = /^(F\d{3})-(.+)$/u.exec(name);
  if (!match) {
    fail(`Feature directory name must match F{nnn}-{slug}: ${name}`);
  }
  return { code: match[1], slug: match[2], name };
}

function getContractStatus(contractFile) {
  const text = readText(contractFile);
  const match = /- Status:\s*([^\n]+)/iu.exec(text);
  return match ? match[1].trim().toLowerCase() : '';
}

function getAcIds(taskFile) {
  const text = readText(taskFile);
  const matches = text.match(/AC-\d{2}/g) || [];
  return [...new Set(matches)];
}

function checkPlanApproved(featureDir) {
  const planFile = path.join(featureDir, 'plan.md');
  if (!exists(planFile)) {
    fail(`Missing plan.md: ${toPosix(path.relative(repoRoot, planFile))}`);
  }
  const frontmatter = readFrontmatter(planFile);
  requirePlanSections(planFile);
  if ((frontmatter.plan_status || '').toLowerCase() !== 'approved') {
    fail(`plan.md is not approved: ${toPosix(path.relative(repoRoot, planFile))}`);
  }
  if (!frontmatter.approved_at) {
    fail(`plan.md approved_at is empty: ${toPosix(path.relative(repoRoot, planFile))}`);
  }
}

function verifyContract(featureDir) {
  const contractFile = path.join(featureDir, 'contract.md');
  if (!exists(contractFile)) {
    fail(`Missing contract.md: ${toPosix(path.relative(repoRoot, contractFile))}`);
  }
  const status = getContractStatus(contractFile);
  if (!['frozen', 'implemented'].includes(status)) {
    fail(`contract.md status must be frozen or implemented: ${toPosix(path.relative(repoRoot, contractFile))}`);
  }
}

function checkTaskTraceability(featureDir) {
  const taskFile = path.join(featureDir, 'TASK.md');
  const testPlanFile = path.join(featureDir, 'test-plan.md');
  if (!exists(taskFile)) {
    fail(`Missing TASK.md: ${toPosix(path.relative(repoRoot, taskFile))}`);
  }
  if (!exists(testPlanFile)) {
    fail(`Missing test-plan.md: ${toPosix(path.relative(repoRoot, testPlanFile))}`);
  }
  const acIds = getAcIds(taskFile);
  if (acIds.length === 0) {
    console.log(`No AC ids found in ${toPosix(path.relative(repoRoot, taskFile))}; skip traceability.`);
    return;
  }
  const testPlanText = readText(testPlanFile);
  const missing = acIds.filter((id) => !testPlanText.includes(id));
  if (missing.length > 0) {
    fail(`test-plan.md missing AC ids ${missing.join(', ')} for ${path.basename(featureDir)}`);
  }
}

function checkCodeReviewVerdict(featureDir) {
  const reportFile = path.join(featureDir, 'reports', 'code-review-report.md');
  if (!exists(reportFile)) {
    console.log(`No code-review-report.md under ${toPosix(path.relative(repoRoot, path.join(featureDir, 'reports')))}; skip verdict check.`);
    return;
  }
  const text = readText(reportFile).toUpperCase();
  if (text.includes('CHANGES_REQUIRED')) {
    fail(`Code review verdict is still CHANGES_REQUIRED: ${toPosix(path.relative(repoRoot, reportFile))}`);
  }
}

function checkFeatureArtifacts(featureDir, options = {}) {
  const required = ['plan.md', 'TASK.md', 'contract.md', 'test-plan.md'];
  for (const name of required) {
    const full = path.join(featureDir, name);
    if (!exists(full)) {
      fail(`Missing feature artifact: ${toPosix(path.relative(repoRoot, full))}`);
    }
  }
  for (const dir of ['reports', 'sql']) {
    const full = path.join(featureDir, dir);
    if (!exists(full) || !fs.statSync(full).isDirectory()) {
      fail(`Missing feature directory: ${toPosix(path.relative(repoRoot, full))}`);
    }
  }
  if (!options.skipCodeReviewVerdict) {
    checkCodeReviewVerdict(featureDir);
  }
}

function initFeature(args) {
  const slug = takeOption(args, '--slug');
  const title = takeOption(args, '--title');
  assertNoExtraArgs(args);
  if (!slug || !title) {
    fail('Usage: init-feature --slug <slug> --title <title>');
  }
  const featuresRoot = path.join(repoRoot, 'docs', 'features');
  const nextNumberFile = path.join(featuresRoot, 'NEXT_FEATURE_NUMBER.txt');
  if (!exists(nextNumberFile)) {
    fail(`Missing ${toPosix(path.relative(repoRoot, nextNumberFile))}`);
  }
  const nextRaw = readText(nextNumberFile).trim();
  if (!/^\d+$/u.test(nextRaw)) {
    fail('NEXT_FEATURE_NUMBER.txt must contain an integer');
  }
  const featureNumber = Number.parseInt(nextRaw, 10);
  const nnn = String(featureNumber).padStart(3, '0');
  const featureCode = `F${nnn}`;
  const featureDir = path.join(featuresRoot, `${featureCode}-${slug}`);
  if (exists(featureDir)) {
    fail(`Feature directory already exists: ${toPosix(path.relative(repoRoot, featureDir))}`);
  }
  ensureDir(path.join(featureDir, 'reports'));
  ensureDir(path.join(featureDir, 'sql'));

  const templates = {
    'plan.md': path.join(featuresRoot, 'plan-template.md'),
    'TASK.md': path.join(featuresRoot, 'TASK-template.md'),
    'contract.md': path.join(featuresRoot, 'contract-template.md'),
    'test-plan.md': path.join(featuresRoot, 'test-plan-template.md'),
  };
  const replacements = new Map([
    ['{nnn}', nnn],
    ['{feature-slug}', slug],
    ['{feature-name}', title],
    ['{feature-title}', title],
    ['{id}', featureCode],
    ['{agent-name}', 'codex'],
    ['YYYY-MM-DD', new Date().toISOString().slice(0, 10)],
  ]);
  for (const [name, template] of Object.entries(templates)) {
    let text = readText(template);
    for (const [needle, value] of replacements.entries()) {
      text = text.split(needle).join(value);
    }
    writeText(path.join(featureDir, name), text);
  }
  writeText(nextNumberFile, `${featureNumber + 1}\n`);
  console.log(`Created feature scaffold: ${toPosix(path.relative(repoRoot, featureDir))}`);
}

function syncCodex() {
  ensureDir(path.join(repoRoot, '.codex', 'agents'));
  ensureDir(path.join(repoRoot, '.codex', 'skills'));
  ensureDir(path.join(repoRoot, '.codex', 'templates'));
  ensureDir(path.join(repoRoot, '.codex', 'workflows'));

  const agentSource = path.join(repoRoot, '.agents', 'agents');
  if (exists(agentSource)) {
    for (const entry of fs.readdirSync(agentSource, { withFileTypes: true })) {
      if (!entry.isFile() || !entry.name.endsWith('.md')) continue;
      writeText(path.join(repoRoot, '.codex', 'agents', entry.name), readText(path.join(agentSource, entry.name)));
    }
  }

  const skillsSource = path.join(repoRoot, '.agents', 'skills');
  if (exists(skillsSource)) {
    for (const entry of fs.readdirSync(skillsSource, { withFileTypes: true })) {
      if (!entry.isDirectory()) continue;
      const sourceFile = path.join(skillsSource, entry.name, 'SKILL.md');
      if (!exists(sourceFile)) continue;
      writeText(path.join(repoRoot, '.codex', 'skills', entry.name, 'SKILL.md'), readText(sourceFile));
    }
  }

  const templateMap = {
    'plan.md': path.join(repoRoot, 'docs', 'features', 'plan-template.md'),
    'TASK.md': path.join(repoRoot, 'docs', 'features', 'TASK-template.md'),
    'contract.md': path.join(repoRoot, 'docs', 'features', 'contract-template.md'),
    'test-plan.md': path.join(repoRoot, 'docs', 'features', 'test-plan-template.md'),
  };
  for (const [name, source] of Object.entries(templateMap)) {
    if (exists(source)) {
      writeText(path.join(repoRoot, '.codex', 'templates', name), readText(source));
    }
  }
  console.log('Codex scaffold sync complete.');
}

function hasPytest() {
  return runCapture('python', ['-m', 'pytest', '--version']).status === 0;
}

function runPythonTests() {
  const env = { ...process.env, PYTHONPATH: path.join(repoRoot, 'src') };
  const args = hasPytest()
    ? ['-m', 'pytest']
    : ['-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test*.py'];
  const result = cp.spawnSync('python', args, {
    cwd: repoRoot,
    env,
    stdio: 'inherit',
    shell: process.platform === 'win32',
    encoding: 'utf8',
  });
  if (result.status !== 0) {
    fail(`Command failed: python ${args.join(' ')}`);
  }
  return hasPytest() ? 'pytest' : 'unittest';
}

function doctor(args) {
  const asJson = takeFlag(args, '--json');
  assertNoExtraArgs(args);
  const commandChecks = [
    ['python', runCapture('python', ['--version']).status === 0],
    ['node', runCapture('node', ['--version']).status === 0],
    ['test-runner', hasPytest() || runCapture('python', ['-m', 'unittest', '--help']).status === 0],
  ];
  const report = {
    repoRoot,
    commands: commandChecks.map(([name, ok]) => ({ name, ok })),
    files: [
      'AGENTS.md',
      'project.md',
      '.codex/README.md',
      'docs/features/README.md',
      'tools/ai-scaffold/dist/cli.js',
    ].map((file) => ({ file, ok: exists(path.join(repoRoot, file)) })),
  };
  if (asJson) {
    console.log(JSON.stringify(report, null, 2));
    return;
  }
  console.log('=== Scaffold Doctor ===');
  console.log(`Repo root: ${repoRoot}`);
  console.log('Commands:');
  for (const entry of report.commands) {
    console.log(`- ${entry.name}: ${entry.ok ? 'OK' : 'MISSING'}`);
  }
  console.log('Files:');
  for (const entry of report.files) {
    console.log(`- ${entry.file}: ${entry.ok ? 'OK' : 'MISSING'}`);
  }
}

function checkBuildFeaturePrereqs(args) {
  const input = args.shift();
  assertNoExtraArgs(args);
  if (!input) {
    fail('Usage: check-build-feature-prereqs <feature-dir>');
  }
  const featureDir = resolveRepoPath(input);
  if (!exists(featureDir)) {
    fail(`Feature directory does not exist: ${input}`);
  }
  checkPlanApproved(featureDir);
  const feature = getFeatureName(featureDir);
  const required = [
    path.join(repoRoot, '.omx', 'specs', `deep-interview-${feature.slug}.md`),
    path.join(repoRoot, '.omx', 'plans', `prd-${feature.slug}.md`),
    path.join(repoRoot, '.omx', 'plans', `test-spec-${feature.slug}.md`),
  ];
  const missing = required.filter((file) => !exists(file));
  if (missing.length > 0) {
    fail(`Missing OMX planning artifacts:\n- ${missing.map((file) => toPosix(path.relative(repoRoot, file))).join('\n- ')}`);
  }
  console.log(`build-feature prerequisites passed: ${feature.name}`);
}

function checkPlanApprovedCommand(args) {
  const input = args.shift();
  assertNoExtraArgs(args);
  if (!input) {
    fail('Usage: check-plan-approved <feature-dir>');
  }
  const featureDir = resolveRepoPath(input);
  checkPlanApproved(featureDir);
  console.log(`Plan approved: ${toPosix(path.relative(repoRoot, path.join(featureDir, 'plan.md')))}.`);
}

function verifyContractCommand(args) {
  const input = args.shift();
  assertNoExtraArgs(args);
  if (!input) {
    const featuresRoot = path.join(repoRoot, 'docs', 'features');
    if (!exists(featuresRoot)) return;
    for (const entry of fs.readdirSync(featuresRoot, { withFileTypes: true })) {
      if (!entry.isDirectory() || !/^F\d{3}-/u.test(entry.name)) continue;
      verifyContract(path.join(featuresRoot, entry.name));
    }
    console.log('All checked contracts are ready.');
    return;
  }
  verifyContract(resolveRepoPath(input));
  console.log('Contract ready.');
}

function checkTaskTraceabilityCommand(args) {
  const input = args.shift();
  assertNoExtraArgs(args);
  if (!input) {
    fail('Usage: check-task-traceability <feature-dir>');
  }
  checkTaskTraceability(resolveRepoPath(input));
  console.log('AC traceability check passed.');
}

function checkCodeReviewVerdictCommand(args) {
  const input = args.shift();
  assertNoExtraArgs(args);
  if (!input) {
    fail('Usage: check-code-review-verdict <feature-dir>');
  }
  checkCodeReviewVerdict(resolveRepoPath(input));
  console.log('Code review verdict check passed.');
}

function checkFeatureArtifactsCommand(args) {
  const skipCodeReviewVerdict = takeFlag(args, '--skip-code-review-verdict');
  const input = args.shift();
  assertNoExtraArgs(args);
  if (!input) {
    fail('Usage: check-feature-artifacts <feature-dir>');
  }
  checkFeatureArtifacts(resolveRepoPath(input), { skipCodeReviewVerdict });
  console.log('Feature artifact check passed.');
}

function gate(args) {
  const skipTests = takeFlag(args, '--skip-tests');
  const skipCodeReviewVerdict = takeFlag(args, '--skip-code-review-verdict');
  const featureDirOption = takeOption(args, '--feature-dir');
  assertNoExtraArgs(args);

  if (featureDirOption) {
    const featureDir = resolveRepoPath(featureDirOption);
    checkPlanApproved(featureDir);
    verifyContract(featureDir);
    checkTaskTraceability(featureDir);
    checkFeatureArtifacts(featureDir, { skipCodeReviewVerdict });
  }

  runChecked('python', ['-m', 'compileall', 'src', 'tests']);
  let runner = 'skipped';
  if (!skipTests) {
    runner = runPythonTests();
  }
  console.log(`Gate passed.${runner === 'skipped' ? '' : ` Tests: ${runner}.`}`);
}

function startNextFeature(args) {
  const taskId = takeOption(args, '--task-id');
  const slug = takeOption(args, '--slug');
  const title = takeOption(args, '--title');
  const scaffold = takeFlag(args, '--scaffold');
  assertNoExtraArgs(args);
  const nextRaw = readText(path.join(repoRoot, 'docs', 'features', 'NEXT_FEATURE_NUMBER.txt')).trim();
  const nnn = String(Number.parseInt(nextRaw, 10)).padStart(3, '0');
  const suggestion = `F${nnn}-${slug || 'feature-slug'}`;
  console.log(`Next feature suggestion${taskId ? ` for ${taskId}` : ''}: ${suggestion}`);
  if (scaffold) {
    const initArgs = ['--slug', slug || 'feature-slug', '--title', title || 'Feature Title'];
    initFeature(initArgs);
  }
}

const commands = {
  'init-feature': initFeature,
  'sync-codex': syncCodex,
  'doctor': doctor,
  'env-report': doctor,
  'gate': gate,
  'check-build-feature-prereqs': checkBuildFeaturePrereqs,
  'check-plan-approved': checkPlanApprovedCommand,
  'verify-contract': verifyContractCommand,
  'check-task-traceability': checkTaskTraceabilityCommand,
  'check-code-review-verdict': checkCodeReviewVerdictCommand,
  'check-feature-artifacts': checkFeatureArtifactsCommand,
  'start-next-feature': startNextFeature,
};

function main() {
  const [, , commandName, ...rest] = process.argv;
  if (!commandName || commandName === '--help' || commandName === 'help') {
    console.log('Usage: node tools/ai-scaffold/dist/cli.js <init-feature|sync-codex|doctor|gate|check-build-feature-prereqs|check-plan-approved|verify-contract|check-task-traceability|check-code-review-verdict|check-feature-artifacts|start-next-feature> [options]');
    return;
  }
  const handler = commands[commandName];
  if (!handler) {
    fail(`Unknown command: ${commandName}`);
  }
  handler(rest);
}

main();
