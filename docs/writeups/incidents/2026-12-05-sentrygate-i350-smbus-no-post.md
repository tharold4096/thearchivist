---
title: Sentry Gate beeps twice and won't POST with the Intel I350 installed
date: 2026-12-05
type: incident
status: complete
hosts: [sentrygate]
tags: [hardware, networking, pcie, smbus]
summary: >-
  With a Dell-branded Intel I350-T4 in the x16 slot, the Inspiron 530 beeped twice on repeat ("no memory") and
  never finished POST. The card's PCIe SMBus pins (B5/B6) interfered with the BIOS reading the RAM's SPD chips.
  Taping over those two gold fingers fixed it, and the card now runs at gigabit.
verified: 2026-12-05
open: 0
---

# Sentry Gate beeps twice and won't POST with the Intel I350 installed

## At a glance

| | |
|---|---|
| **Symptom** | Two beeps, repeating, at power-on. No video, no boot. Only with the I350 installed |
| **Impact** | Lab offline (no gateway, DNS or Tailscale) while Sentry was down. Family network unaffected |
| **Root cause** | The I350's SMBus pins (PCIe B5 = SMCLK, B6 = SMDAT) sit on the same bus the BIOS uses to read the DIMMs' SPD chips. With the card in, the read failed, so the BIOS reported no memory |
| **Fix** | A ~2 mm strip of electrical tape over gold fingers B5 and B6 on the card's component side |
| **Prevention** | Recorded on the [host page](../../../hosts/physical/sentrygate/README.md). Any server-pulled NIC going into a desktop gets this check first. If the card ever comes out, check that the tape is still in place |
| **Detected by** | A person noticed (POST beeps) |

## The card

A Dell-branded Intel I350-T4 quad-port gigabit NIC (Dell part THGMP), pulled from a server. It is PCIe 2.1 x4 and went into the Inspiron 530's x16 slot, the only free slot wide enough. `pciconf` reads it as `8086:1521`, subsystem `8086:5001`.

![The Dell THGMP Intel I350-T4, component (B) side up, bracket on the left. The short group of gold fingers below the "B1 J4 B11" silkscreen is pins B1–B11.](https://raw.githubusercontent.com/tharold4096/thearchivist/main/docs/assets/sentrygate-i350/i350-card-b-side.webp)

## Timeline

All on 2026-12-05. Clock times are given only where a command recorded them.

| Time | Event |
|---|---|
| 12:33 | Pre-install read of Sentry: x16 slot empty, LAN on onboard `em0` at 100baseTX |
| — | I350 installed in the x16 slot. Power-on gives two beeps on repeat and nothing else. Powered off |
| — | Booted without the card: clean POST. The board, RAM and the rest were fine |
| — | Card reseated and judged fully seated. Still beeps with it in |
| — | Diagnosed as the SMBus/SPD conflict. Tape applied over B5/B6. The first strip ended at the top of the gold and was barely holding, so it was redone longer |
| — | Card back in: **clean POST, no beeps**. OPNsense boots and lists `igb0`–`igb3` |
| 13:49 | After the LAN move and a reboot ([change writeup](../changes/2026-12-05-sentrygate-lan-gigabit-i350.md)): `igb3` up at 1000baseT, whole lab verified |

## Diagnosis

| Hypothesis | Test | Result |
|---|---|---|
| Firewall or OS config | Two beeps come from the BIOS during POST, before OPNsense loads | ruled out |
| A DIMM knocked loose during the install (two beeps = "no memory detected" in Dell's beep table for this era, and the x16 slot is next to the RAM) | Boot with the card removed | ruled out: clean POST without the card |
| Card not fully seated, or the bracket levering it out | Reseat and check | ruled out: seated, still beeps |
| The x16 slot won't take a non-graphics card | Not needed in the end. The tape fix worked, and the card is detected and linked | ruled out |
| SMBus conflict on pins B5/B6 | Insulate B5/B6 and boot | **confirmed**: clean POST |

## Root cause

PCIe edge connectors carry two optional SMBus pins, **B5 (SMCLK) and B6 (SMDAT)**. In a server, the management controller (iDRAC on a Dell) uses them to talk to the NIC out of band, and server NICs like this I350 connect to them. On a desktop such as the Inspiron 530, the same SMBus is how the BIOS reads each DIMM's SPD chip during POST to learn what memory is installed.

With the I350 on the bus, the SPD reads failed. The BIOS concluded there was no RAM and gave its "no memory" beep code, so the beeps pointed at RAM even though the RAM was fine. Others have reported the same symptom with server NICs, including the I350-T4, X520 and BCM5720, in desktop and workstation boards, with the same fix.

## Fix

The plan was to insulate fingers B5 and B6 so the card never connects to the desktop's SMBus. The data path (PCIe lanes) uses other pins and isn't affected.

1. **Pick the side.** Tape goes on the **B side**, the component side with the heatsink and Intel logo. The other side stays bare.
2. **Find the pins.** The short group of gold fingers at the bracket end, before the key notch, is B1–B11. This card has it printed on the board: `B1 … J4 … B11`. Count from the bracket end, B1 first, and tape fingers **5 and 6**. That leaves four bare fingers to the left of the tape and five to the right.
3. **Clean.** Wipe the fingers with isopropyl alcohol and let them dry. Skin oil from handling stops tape sticking.
4. **Cut.** Stick electrical tape to a cutting surface and slice a strip about 2 mm wide with a hobby knife.
5. **Apply.** Lay it vertically from the very bottom edge of the fingers **up past the gold onto the green board**, about 5 mm. The part on the board is what holds it down. A strip that stops where the gold stops will peel back when the card goes in, which is what happened on the first try. Rub it down hard along both edges. Warming it for ~10 s helps electrical tape stick.
6. **Check.** Under good light, fingers 4 and 7 must be completely bare gold.
7. **Insert.** With the power unplugged, push the card straight down in one move without rocking it, so the slot contacts don't drag the tape off. Screw the bracket in and power on.

![Close-up of the edge connector: four bare fingers, black tape over B5 and B6 running up onto the board, five bare fingers, then the notch and the long group starting at B12.](https://raw.githubusercontent.com/tharold4096/thearchivist/main/docs/assets/sentrygate-i350/i350-b5-b6-tape.webp)

Electrical tape is thicker than the usual Kapton, so the card goes into the slot a little stiffly. If tape ever won't stay put, a thin coat of clear nail polish on just B5 and B6 does the same job without peeling, and acetone removes it.

**What it gives up:** out-of-band SMBus management of the NIC, which a desktop never uses.

## Verification

```text
# no beeps; OPNsense lists all four ports
$ ifconfig -l
igb0 igb1 igb2 igb3 em0 bge0 lo0 enc0 pfsync0 pflog0 tailscale0

$ pciconf -lc igb0
    cap 10[a0] = PCI-Express 2 endpoint max data 128(512) FLR RO NS
                 link x4(x4) speed 2.5(5.0) ASPM disabled(L0s/L1)

$ ifconfig igb3
	media: Ethernet autoselect (1000baseT <full-duplex>)
	status: active
```

The link reads **x4 at 2.5 GT/s**: all four lanes trained, at PCIe 1.x speed because the G33's x16 slot is PCIe 1.x. The card supports 5.0 GT/s. Four lanes at 2.5 GT/s is about 8 Gbit/s each way after encoding overhead. That's far more than four gigabit ports need, so the older slot costs nothing here.

Two later reboots (the one in the [change writeup](../changes/2026-12-05-sentrygate-lan-gigabit-i350.md), and the earlier boot after taping) POSTed without beeps.

## What happened next

Once the card was in, the lab cable was moved to the new card before LAN was reassigned, so nothing answered on 192.168.10.1 for a while. LAN was then moved to `igb3`, which brought out two more problems: the console wizard dropped the Tailscale `opt1` interface, and the lab route stayed on `em0`. Both are in the [change writeup](../changes/2026-12-05-sentrygate-lan-gigabit-i350.md).

## Prevention

- **The host page** records that this card has tape on B5/B6 and why, so nobody "cleans it up" later.
- **Any server-pulled NIC or HBA going into a desktop board:** if it causes beeps or a no-POST that clears when the card is removed, try the B5/B6 fix before blaming the slot or the card.
- **If the card ever comes out:** check the tape is still on B5/B6 and didn't bunch up or stay behind in the slot.
