<?php
// One-shot seed for Heimdall on CT 103: admin + family users and their tiles.
// Run as: php heimdall-seed.php /opt/Heimdall   (prints generated passwords once)
$root = $argv[1];
$db = new PDO("sqlite:$root/database/app.sqlite");
$db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
$now = date('Y-m-d H:i:s');
$cdn = 'https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons';
$iconDir = "$root/storage/app/public/icons";
@mkdir($iconDir, 0755, true);

function pw() { return rtrim(strtr(base64_encode(random_bytes(12)), '+/', 'Az'), '='); }

$db->beginTransaction();

// Users: id 1 = admin (only id 1 may manage users), id 2 = family (public front page).
$adminPw = pw(); $familyPw = pw();
$db->prepare("UPDATE users SET password=?, public_front=0, updated_at=? WHERE id=1")
   ->execute([password_hash($adminPw, PASSWORD_BCRYPT), $now]);
if (!$db->query("SELECT 1 FROM users WHERE username='family'")->fetchColumn()) {
    $db->prepare("INSERT INTO users (username,email,password,public_front,created_at,updated_at) VALUES ('family','family@home.arpa',?,1,?,?)")
       ->execute([password_hash($familyPw, PASSWORD_BCRYPT), $now, $now]);
}
$familyId = (int)$db->query("SELECT id FROM users WHERE username='family'")->fetchColumn();

// [title, url, icon path under dashboard-icons, colour, note (doc only: items.description is Heimdall JSON config)]
$family = [
  ['Jellyfin',    'https://jellyfin.home.arpa',    'png/jellyfin.png',    '#1b1f3b', 'Movies & TV'],
  ['Immich',      'https://immich.home.arpa',      'svg/immich.svg',      '#24324a', 'Photos'],
  ['Nextcloud',   'https://nextcloud.home.arpa',   'png/nextcloud.png',   '#0b3a5c', 'Files'],
  ['Vaultwarden', 'https://vaultwarden.home.arpa', 'png/vaultwarden.png', '#1c2b45', 'Passwords'],
];
$admin = [
  ['Proxmox VE',     'https://192.168.10.202:8006', 'png/proxmox.png',               '#3a2a1a', 'thearchivist'],
  ['Proxmox Backup', 'https://192.168.10.220:8007', 'png/proxmox-backup-server.png', '#3a2a1a', 'PBS (VM 150)'],
  ['Sentry Gate',    'https://192.168.10.1',        'png/pfsense.png',               '#1e2f40', 'Firewall / DNS'],
  ['Checkmk',        'https://checkmk.home.arpa',   'png/checkmk.png',               '#183a2c', 'Monitoring'],
  ['Wazuh',          'https://wazuh.home.arpa',     'png/wazuh.png',                 '#18323f', 'SIEM'],
  ['ntfy',           'http://ntfy.home.arpa',       'png/ntfy.png',                  '#21363a', 'Alerts'],
  ['Jellyfin',       'https://jellyfin.home.arpa',  'png/jellyfin.png',              '#1b1f3b', 'Media'],
  ['Immich',         'https://immich.home.arpa',    'svg/immich.svg',                '#24324a', 'Photos'],
  ['Nextcloud',      'https://nextcloud.home.arpa', 'png/nextcloud.png',             '#0b3a5c', 'Files'],
  ['Collabora',      'https://collabora.home.arpa/browser/dist/admin/admin.html', 'png/collabora-online.png', '#2f2b45', 'Office admin'],
  ['Vaultwarden',    'https://vaultwarden.home.arpa','png/vaultwarden.png',          '#1c2b45', 'Passwords'],
  ['Sure',           'https://budget.home.arpa',    'png/sure.png',                  '#26331f', 'Budget'],
  // Media-automation tiles are added from a local-only list (not in this repo).
];

$ins = $db->prepare('INSERT INTO items (title,colour,icon,url,pinned,"order",type,user_id,created_at,updated_at) VALUES (?,?,?,?,1,?,0,?,?,?)');
$tag = $db->prepare('INSERT INTO item_tag (item_id,tag_id,created_at,updated_at) VALUES (?,0,?,?)');
foreach ([[1, $admin], [$familyId, $family]] as [$uid, $tiles]) {
    $chk = $db->prepare('SELECT COUNT(*) FROM items WHERE user_id=? AND type=0 AND deleted_at IS NULL');
    $chk->execute([$uid]);
    if ($chk->fetchColumn() > 0) { echo "user $uid already has tiles, skipping\n"; continue; }
    foreach ($tiles as $i => [$title, $url, $src, $colour, $desc]) {
        $file = 'icons/' . basename($src);
        if (!is_file("$root/storage/app/public/$file")) {
            $data = file_get_contents("$cdn/$src");
            if ($data === false) { throw new RuntimeException("icon download failed: $src"); }
            file_put_contents("$root/storage/app/public/$file", $data);
        }
        $ins->execute([$title, $colour, $file, $url, $i, $uid, $now, $now]);
        $tag->execute([$db->lastInsertId(), $now, $now]);
    }
    echo "user $uid: " . count($tiles) . " tiles\n";
}
$db->commit();
$out = '/root/heimdall-initial-passwords.txt';
umask(077);
file_put_contents($out, "admin:  $adminPw\nfamily: $familyPw\n");
echo "passwords written to $out\n";
