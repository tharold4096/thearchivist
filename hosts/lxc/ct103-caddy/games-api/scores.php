<?php
// Game Vibes high scores: the shared leaderboard behind games.home.arpa/api/scores.
// Lives at /srv/games-api/scores.php on CT 103, run by PHP-FPM; Caddy sends /api/scores here.
//
//   GET  /api/scores                          every game's top 10
//   POST /api/scores  {game, name, score}     save a score (kept only if it beats that name's own record)
//
// Only games in /srv/games/games.json with "best": "time" (lower wins) or "points" (higher wins) take scores.
// Scores are whatever the browser sends: there are no logins, so this is for fun among the family, not proof.
//
// On CT 103 (as www-data, so the database stays writable for PHP-FPM):
//   runuser -u www-data -- php /srv/games-api/scores.php list [game]
//   runuser -u www-data -- php /srv/games-api/scores.php delete <game> <name>

const DB_PATH    = '/var/lib/games-scores/scores.sqlite';
const GAMES_JSON = '/srv/games/games.json';
const ORIGIN     = 'https://games.home.arpa';
const TOP        = 10;     // shown per game
const KEEP       = 500;    // stored per game; the worst beyond this are dropped
const NAME_MAX   = 12;
const POSTS_PER_HOUR = 30; // per client address

function db(): PDO {
  $path = getenv('SCORES_DB') ?: DB_PATH;
  $db = new PDO("sqlite:$path", null, null, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC]);
  $db->exec('PRAGMA busy_timeout = 3000; PRAGMA journal_mode = WAL;');
  $db->exec('CREATE TABLE IF NOT EXISTS scores (
      game TEXT NOT NULL, name TEXT NOT NULL, name_key TEXT NOT NULL, score REAL NOT NULL, at INTEGER NOT NULL,
      PRIMARY KEY (game, name_key))');
  $db->exec('CREATE TABLE IF NOT EXISTS posts (ip TEXT NOT NULL, at INTEGER NOT NULL)');
  $db->exec('CREATE INDEX IF NOT EXISTS posts_ip ON posts (ip, at)');
  return $db;
}

// game name => "time" | "points", from the menu's own list.
function games(): array {
  $list = json_decode((string) @file_get_contents(getenv('GAMES_JSON') ?: GAMES_JSON), true);
  $out = [];
  foreach (is_array($list) ? $list : [] as $g) {
    if (is_string($g['name'] ?? null) && in_array($g['best'] ?? null, ['time', 'points'], true)) $out[$g['name']] = $g['best'];
  }
  return $out;
}

function order(string $kind): string { return $kind === 'time' ? 'ASC' : 'DESC'; }

function top(PDO $db, string $game, string $kind, int $limit = TOP): array {
  $q = $db->prepare('SELECT name, score, at FROM scores WHERE game = ? ORDER BY score ' . order($kind) . ', at ASC LIMIT ' . $limit);
  $q->execute([$game]);
  return array_map(fn($r) => ['name' => $r['name'], 'score' => (float) $r['score'], 'at' => (int) $r['at']], $q->fetchAll());
}

function reply(int $status, array $body): never {
  http_response_code($status);
  header('Content-Type: application/json; charset=utf-8');
  header('X-Content-Type-Options: nosniff');
  echo json_encode($body, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
  exit;
}

// Letters, digits, spaces and a few marks; spaces squeezed; 1-12 characters.
function clean_name($name): ?string {
  if (!is_string($name)) return null;
  $name = trim(preg_replace('/\s+/u', ' ', $name) ?? '');
  if (!preg_match('/^[\p{L}\p{N} .\'_-]{1,' . NAME_MAX . '}$/u', $name)) return null;
  return $name;
}

function valid_score($score, string $kind): ?float {
  if (!is_int($score) && !is_float($score)) return null;
  $score = (float) $score;
  if (!is_finite($score)) return null;
  if ($kind === 'time' && ($score < 1 || $score > 24 * 3600)) return null;          // a second to a day
  if ($kind === 'points' && ($score < 1 || $score > 1e12)) return null;
  return $kind === 'time' ? round($score, 3) : floor($score);
}

// ---- command line, for the admin on CT 103 ---------------------------------------------------
if (PHP_SAPI === 'cli') {
  // As root, SQLite could leave root-owned -wal/-shm files that PHP-FPM (www-data) then can't write.
  if (function_exists('posix_geteuid') && posix_geteuid() === 0) {
    fwrite(STDERR, "run it as www-data: runuser -u www-data -- php " . $argv[0] . " ...\n"); exit(2);
  }
  $db = db(); $games = games(); [$_, $cmd, $game, $name] = $argv + [null, 'list', null, null];
  if ($cmd === 'list') {
    foreach ($games as $g => $kind) {
      if ($game && $g !== $game) continue;
      echo "$g ($kind)\n";
      foreach (top($db, $g, $kind, KEEP) as $i => $r) printf("  %3d. %-12s %s  %s\n", $i + 1, $r['name'], $r['score'], date('Y-m-d H:i', $r['at']));
    }
  } elseif ($cmd === 'delete' && $game && $name !== null) {
    $q = $db->prepare('DELETE FROM scores WHERE game = ? AND name_key = ?');
    $q->execute([$game, mb_strtolower(trim($name))]);
    echo $q->rowCount() ? "deleted\n" : "no such score\n";
  } else {
    fwrite(STDERR, "usage: php scores.php list [game] | delete <game> <name>\n"); exit(2);
  }
  exit(0);
}

// ---- HTTP --------------------------------------------------------------------------------------
header('Cache-Control: no-store');
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
try {
  $games = games();

  if ($method === 'GET') {
    $db = db(); $all = [];
    foreach ($games as $g => $kind) $all[$g] = ['kind' => $kind, 'top' => top($db, $g, $kind)];
    reply(200, ['games' => $all]);
  }

  if ($method !== 'POST') { header('Allow: GET, POST'); reply(405, ['error' => 'method not allowed']); }

  // Only the menu's own page may post: other sites' pages in a family browser can't.
  $origin = $_SERVER['HTTP_ORIGIN'] ?? '';
  $allowed = getenv('SCORES_ORIGIN') ?: ORIGIN;
  if ($origin !== $allowed) reply(403, ['error' => 'wrong origin']);
  if (!str_starts_with(strtolower($_SERVER['CONTENT_TYPE'] ?? ''), 'application/json')) reply(415, ['error' => 'send JSON']);
  $raw = file_get_contents('php://input', false, null, 0, 1025);
  if ($raw === false || strlen($raw) > 1024) reply(413, ['error' => 'too big']);
  $in = json_decode($raw, true);
  if (!is_array($in)) reply(400, ['error' => 'bad JSON']);

  $game = $in['game'] ?? null;
  if (!is_string($game) || !isset($games[$game])) reply(400, ['error' => 'that game has no high scores']);
  $kind = $games[$game];
  $name = clean_name($in['name'] ?? null);
  if ($name === null) reply(400, ['error' => 'name: 1-' . NAME_MAX . ' letters, digits or spaces']);
  $score = valid_score($in['score'] ?? null, $kind);
  if ($score === null) reply(400, ['error' => 'that score is out of range']);

  $db = db(); $now = time(); $ip = $_SERVER['REMOTE_ADDR'] ?? '?';
  $db->beginTransaction();
  $db->prepare('DELETE FROM posts WHERE at < ?')->execute([$now - 3600]);
  $q = $db->prepare('SELECT COUNT(*) FROM posts WHERE ip = ?'); $q->execute([$ip]);
  if ((int) $q->fetchColumn() >= POSTS_PER_HOUR) { $db->rollBack(); reply(429, ['error' => 'too many saves; try again later']); }
  $db->prepare('INSERT INTO posts (ip, at) VALUES (?, ?)')->execute([$ip, $now]);

  $key = mb_strtolower($name);
  $q = $db->prepare('SELECT score FROM scores WHERE game = ? AND name_key = ?'); $q->execute([$game, $key]);
  $old = $q->fetchColumn();
  $better = $old === false || ($kind === 'time' ? $score < (float) $old : $score > (float) $old);
  if ($better) {
    $db->prepare('INSERT INTO scores (game, name, name_key, score, at) VALUES (?, ?, ?, ?, ?)
                  ON CONFLICT (game, name_key) DO UPDATE SET name = excluded.name, score = excluded.score, at = excluded.at')
       ->execute([$game, $name, $key, $score, $now]);
    // Keep each game's table bounded.
    $db->prepare('DELETE FROM scores WHERE game = ? AND name_key NOT IN
                  (SELECT name_key FROM scores WHERE game = ? ORDER BY score ' . order($kind) . ', at ASC LIMIT ' . KEEP . ')')
       ->execute([$game, $game]);
  }
  $db->commit();

  $q = $db->prepare('SELECT COUNT(*) FROM scores WHERE game = ? AND (score ' . ($kind === 'time' ? '<' : '>') . ' ?)');
  $q->execute([$game, $better ? $score : (float) $old]);
  reply(200, ['saved' => $better, 'best' => $better ? $score : (float) $old, 'rank' => (int) $q->fetchColumn() + 1, 'top' => top($db, $game, $kind)]);
} catch (Throwable $e) {
  error_log('games scores: ' . $e->getMessage());
  reply(500, ['error' => 'server error']);
}
