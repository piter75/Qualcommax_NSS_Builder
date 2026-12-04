# Orbi application alignment

The existing Build action builds all four Orbi boards in `devices/ipq807x-1g/config`.
That device fragment selects AdGuard Home, pingcheck, pingcheck-ledtrig and
iputils-arping for both default and mesh flavours. `devices/common/config.mesh`
continues to select NSS 11.4 and mesh support; it contains no application policy.
There is no application fragment or local preparation wrapper in this repository.

## Build inputs and upstream updates

The workflow uses `piter75/openwrt` branch `orbi-edma-nss`. Its resolved source
commit is checked out before preparation. The six feeds are pinned to the
commits tested with OpenWrt `01e7c9cea9e727e49efffa5b8d46b9789db257e3`:

| Feed | Commit |
| --- | --- |
| packages | `6e46ddbe2ddaee2b4381dbf1a5046ef942b8265b` |
| routing | `4b9891b9136259f93294a424507ed24c5e8c1cbd` |
| telephony | `5d68d53c160a325ea9d03fce393e051573bcc736` |
| video | `938621437fbf4abdea12792361173dd69164ab16` |
| luci | `978b8a1a75ae00994fbdad30e8c923be25b6b4a3` |
| nss | `bbf1a91565c092b6d74639848a95da8b896140ce` |

These are compatibility pins, not a new update mechanism. Advance them alongside
a reviewed OpenWrt update in the existing workflow. `NSS_REF` accepts a branch,
tag or full commit; preparation uses its resolved commit with `URL^COMMIT`.
Scheduled checks still follow the source branch, while feed changes require
an explicit pin update. A push to main or manual dispatch forces a build.

The normal `scripts/prepare-build.sh` handles both Actions and local preparation.
Its only added feed behavior is reindexing and installing patched feeds before
Kconfig resolution: package-addition patches otherwise remain undiscoverable.
This uses `feeds update -i`, which does not fetch newer feed sources.

The GitHub Linux x86_64 runner uses the pinned Go feed's source bootstrap.
No external Go root or `/work` path is configured for Actions. Linux ARM64 local
hosts need separate host bootstrap provisioning and configuration outside this
repository; it is not part of the firmware package policy.

Keep the downstream changes small when merging upstream builder updates:
package selections belong in the existing group, mesh choices in its existing
fragment, the LED package in its EDMA feed patch, and build inputs in the
existing workflow. The preparation index fix is generic. Retest the patches
against new pins and remove downstream patches when upstream supplies equivalent
behavior. The PPE recipe and workflow are unaffected.

## Service behavior

The EDMA packages patch supplies the release-3 LED helper. No LED device mappings
or credentials are embedded. AdGuard Home and pingcheck use their unmodified
upstream recipes, init scripts, migration scripts and default configuration.

Both applications may start by default. AdGuard may launch its initial setup
listener without an existing YAML file. Pingcheck's stock configuration monitors
WAN against `8.8.8.8`, with its STA monitor disabled. Configure or disable services
as appropriate for each device after installation; there is no image-wide or
model-specific opt-in policy.

Configuration-preserving sysupgrade retains existing YAML/UCI settings through
the upstream conffile mechanism. No custom startup guard or package release bump
is applied: AdGuard remains `0.107.79-r1` and pingcheck remains
`2023.09.25~000a799f-r1` at the pinned feed commit. The normal packages-feed SQM
recipe remains in use; the PPE SQM fork is not added.

## Build records and installation

Each image includes `/etc/orbi-build`, recording source/builder commits, resolved
configuration hash and the Actions run URL. It is image identity, not preserved
device configuration. Releases retain all generated image types, checksums,
package manifest, config/feed metadata, source log, identity and build log.
Use the model's `sysupgrade.bin` for a normal configuration-preserving upgrade;
other image types are retained for recovery or alternative installation.

A successful build does not verify a live upgrade. Review image target, checksum,
full wpad, NSS version and SSH key paths before an authorized installation.
Device backups, personal configuration and credentials do not belong in releases.
