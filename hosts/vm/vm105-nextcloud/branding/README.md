# Nextcloud branding assets

| File | Used as | Set with |
|---|---|---|
| [`archivist-background.jpg`](archivist-background.jpg) | Instance background (login page and default user background) | `occ theming:config background <file>` |

The palette matches the theming settings: primary colour `#cc5500` (burnt orange) and `background_color` `#1c1009` (the image's dark base, shown while it loads).

## archivist-background.jpg

2560×1600 JPEG, made 2026-11-30. It's a deep warm-charcoal base with a burnt-orange glow from the lower left, an amber glow at the upper right, a darker rust glow at the lower right, and light film grain so it doesn't band on large screens. The centre stays dark enough for white login text.

Regenerate it with ImageMagick 7:

```sh
magick -size 2560x1600 xc:'#1c1009' \
 \( -size 2560x1600 radial-gradient:'#cc5500'-none -resize 160%x130% -gravity southwest -crop 2560x1600+0+0 +repage -channel A -evaluate multiply 0.85 +channel \) -gravity center -compose over -composite \
 \( -size 2000x2000 radial-gradient:'#e8892f'-none -channel A -evaluate multiply 0.45 +channel \) -gravity northeast -geometry -500-700 -compose over -composite \
 \( -size 1600x1600 radial-gradient:'#7a2e05'-none -channel A -evaluate multiply 0.7 +channel \) -gravity southeast -geometry -400-500 -compose over -composite \
 -attenuate 0.18 +noise Gaussian -blur 0x0.6 -quality 88 archivist-background.jpg
```

The grain is random, so a regenerated file won't be byte-identical.

Deploy it (from the admin laptop):

```sh
scp archivist-background.jpg root@192.168.10.152:/tmp/
ssh root@192.168.10.152 'chown www-data /tmp/archivist-background.jpg
  sudo -u www-data php /var/www/nextcloud/occ theming:config background /tmp/archivist-background.jpg
  sudo -u www-data php /var/www/nextcloud/occ theming:config background_color "#1c1009"
  rm /tmp/archivist-background.jpg'
```

Undo: `occ theming:config background --reset` and `occ theming:config background_color --reset`.
