# DeskMorph apt repository

The apt repository is a static, signed folder published with GitHub Pages at
<https://tahrik-oss.github.io/deskmorph/apt>.

## How it is built

1. Pushing a `v*` tag runs the **Release** workflow, which builds
   `deskmorph_<version>_all.deb` and attaches it to a GitHub release.
2. When the Release workflow succeeds, the **Apt repository** workflow
   (`.github/workflows/apt.yml`) downloads the `.deb` of every published release, runs
   `build-repo.sh` to write the repository and sign it, and deploys it to GitHub Pages.

All released versions stay in the repository, so users can downgrade with
`sudo apt install deskmorph=<version>`.

To rebuild the repository without a new release, for example after changing the key, run the
workflow by hand: **Actions → Apt repository → Run workflow**.

## One-time setup

### 1. Create a signing key

Use a separate key that only signs this repository. On your own computer:

```sh
gpg --quick-gen-key "DeskMorph apt repository <deskmorph@users.noreply.github.com>" ed25519 sign never
gpg --list-secret-keys --keyid-format long     # note the key ID
```

`ed25519` keys are accepted by apt on Debian 13 and Ubuntu 24.04.

Users keep their own copy of the public key in `/usr/share/keyrings/deskmorph.gpg`, and apt
refuses the repository once that copy has expired. A key with an expiry date therefore means
every user has to download the key again before that date. Unless the key ships in a package
that updates itself, a key without expiry (`never`) is the practical choice.

Back up the secret key somewhere safe and offline. If it is lost or leaks, every user has to
install a new key.

### 2. Add the GitHub secrets

In **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Value |
|---|---|
| `APT_SIGNING_KEY` | Output of `gpg --armor --export-secret-keys <key ID>` |
| `APT_SIGNING_KEY_ID` | The key ID (optional when the exported key is the only one) |
| `APT_SIGNING_PASSPHRASE` | The key's passphrase (leave unset if the key has none) |

### 3. Turn on GitHub Pages

In **Settings → Pages**, set **Source** to **GitHub Actions**.

### 4. Publish

Run **Actions → Apt repository → Run workflow** once. After that the repository updates on every
release.

## Building locally

```sh
./packaging/build-deb.sh /tmp/debs
./packaging/apt/build-repo.sh /tmp/debs /tmp/site      # signs with your default GnuPG key
```

`build-repo.sh` needs `apt-ftparchive` (package `apt-utils`), `gpg` and `xz`.
