<?php
// Add tiles to Heimdall on CT 103 from one or more JSON files. Safe to re-run:
// a tile whose URL the user already has is skipped, and one that was deleted
// from the dashboard stays deleted. Existing tiles are never changed.
// Run as: runuser -u www-data -- php heimdall-add-tiles.php /opt/Heimdall tiles.json [more.json]
// Tile: {"user": "admin", "title": "", "url": "", "icon": "", "colour": "#rrggbb"}
// "icon" is a path under dashboard-icons (png/x.png), a full URL, or a file
// already in storage/app/public/icons (icons/x.svg).
[$self, $root] = $argv;
$cdn = 'https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons';
$pub = "$root/storage/app/public";
$db = new PDO("sqlite:$root/database/app.sqlite");
$db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
$now = date('Y-m-d H:i:s');

$tiles = [];
foreach (array_slice($argv, 2) as $f) {
    $tiles = array_merge($tiles, json_decode(file_get_contents($f), true, 8, JSON_THROW_ON_ERROR));
}

$uid = $db->prepare('SELECT id FROM users WHERE username=?');
$has = $db->prepare('SELECT deleted_at IS NOT NULL FROM items WHERE user_id=? AND type=0 AND rtrim(url,"/")=rtrim(?,"/") ORDER BY 1 LIMIT 1');
$max = $db->prepare('SELECT COALESCE(MAX("order"),-1)+1 FROM items WHERE user_id=? AND type=0 AND deleted_at IS NULL');
// items.description is Heimdall's JSON config, so leave it NULL.
$ins = $db->prepare('INSERT INTO items (title,colour,icon,url,pinned,"order",type,user_id,created_at,updated_at) VALUES (?,?,?,?,1,?,0,?,?,?)');
$tag = $db->prepare('INSERT INTO item_tag (item_id,tag_id,created_at,updated_at) VALUES (?,0,?,?)');

$db->beginTransaction();
foreach ($tiles as $t) {
    $uid->execute([$t['user']]);
    $id = $uid->fetchColumn();
    if ($id === false) { throw new RuntimeException("no user {$t['user']}"); }
    $has->execute([$id, $t['url']]);
    $deleted = $has->fetchColumn();
    if ($deleted !== false) {
        echo "skip {$t['user']}: {$t['title']} (" . ($deleted ? 'was deleted' : 'exists') . ")\n";
        continue;
    }
    $icon = $t['icon'];
    if (!str_starts_with($icon, 'icons/')) {
        $src = str_starts_with($icon, 'http') ? $icon : "$cdn/$icon";
        $icon = 'icons/' . basename($icon);
        if (!is_file("$pub/$icon")) {
            $data = file_get_contents($src);
            if ($data === false) { throw new RuntimeException("icon download failed: $src"); }
            file_put_contents("$pub/$icon", $data);
        }
    } elseif (!is_file("$pub/$icon")) {
        throw new RuntimeException("missing icon $icon");
    }
    $max->execute([$id]);
    $order = (int)$max->fetchColumn();
    $ins->execute([$t['title'], $t['colour'], $icon, $t['url'], $order, $id, $now, $now]);
    $tag->execute([$db->lastInsertId(), $now, $now]);
    echo "add {$t['user']}: {$t['title']}\n";
}
$db->commit();
