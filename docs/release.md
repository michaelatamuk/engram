# Release

## Current flow

A `v*` tag runs `.github/workflows/release.yml`:

1. `wheel` checks that `CHANGELOG.md` has a section for the tag, builds the
   client, runs `python -m build` and uploads `dist/*` as the `wheel` artifact.
2. `image` builds `deploy/Dockerfile` and pushes
   `ghcr.io/<owner>/<repo>:<tag>` and `:latest`.

The workflow currently grants `contents: read` and `packages: write` at the
workflow level. CI also produces CycloneDX SBOMs (`sbom-python.json`,
`web/sbom-web.json`) in the `sbom` job of `.github/workflows/ci.yml`; download
them from the workflow run's artifacts.

## Cosign keyless signing (enable deliberately)

Signing is **not** wired into `release.yml` yet. Enable it only after trying the
steps below on a throwaway tag, because a failed signing step fails the release.

### Required permissions

Keyless signing uses the GitHub Actions OIDC token instead of a long-lived
private key. Add these permissions to the signing job (or the workflow):

```yaml
permissions:
  contents: read      # checkout
  packages: write     # push signatures to ghcr.io
  id-token: write     # mint the OIDC token used by Fulcio
```

`id-token: write` is the permission people usually miss. Keep it scoped to the
job that signs, not to the whole workflow if the build jobs do not need it.

### Sign the image

Install cosign and expose the digest from the build step:

```yaml
      - uses: sigstore/cosign-installer@v3
        with:
          cosign-release: "v3.1.6"
      - id: build
        uses: docker/build-push-action@v6
        with:
          # existing inputs...
      - name: sign image
        env:
          IMAGE: ghcr.io/${{ github.repository }}
        run: |
          cosign sign --yes "${IMAGE}@${{ steps.build.outputs.digest }}"
```

The signature is stored in the registry next to the image (the `sha256-....sig`
tag), so `packages: write` must cover `ghcr.io`.

### Sign the wheel (blob)

```yaml
      - name: sign wheel
        run: |
          for wheel in dist/*.whl; do
            cosign sign-blob --yes "$wheel" \
              --bundle "${wheel}.sigstore.json"
          done
```

Upload the `.sigstore.json` bundles as artifacts, or attach them to the GitHub
release.

### Attest the SBOMs

Generate the SBOMs with the same pinned tools as CI, then sign them as
in-toto attestations against the image digest. Prefer `cosign attest` over
`cosign attach sbom`; the latter is deprecated and does not sign the document.

```yaml
      - name: attest sboms
        env:
          IMAGE: ghcr.io/${{ github.repository }}
        run: |
          cosign attest --yes --predicate sbom-python.json \
            --type cyclonedx "${IMAGE}@${{ steps.build.outputs.digest }}"
          cosign attest --yes --predicate sbom-web.json \
            --type cyclonedx "${IMAGE}@${{ steps.build.outputs.digest }}"
```

### Verify

```bash
cosign verify \
  --certificate-identity-regexp \
    'https://github.com/<owner>/<repo>/.github/workflows/release.yml@refs/tags/v.*' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  ghcr.io/<owner>/<repo>@sha256:<digest>

cosign verify-blob \
  --bundle engram-0.1.1-py3-none-any.whl.sigstore.json \
  --certificate-identity-regexp \
    'https://github.com/<owner>/<repo>/.github/workflows/release.yml@refs/tags/v.*' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  dist/engram-0.1.1-py3-none-any.whl

cosign verify-attestation \
  --type cyclonedx \
  --certificate-identity-regexp \
    'https://github.com/<owner>/<repo>/.github/workflows/release.yml@refs/tags/v.*' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  ghcr.io/<owner>/<repo>@sha256:<digest>
```

Record the verification command in the release notes so downstream users can
check the tag they downloaded.
