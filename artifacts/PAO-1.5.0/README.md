# PAO 1.5.0-dev build artifact

The binary distribution is published as a GitHub Actions artifact, not committed as a repository blob.

- Workflow run: https://github.com/shaman7/PAO-REPORTS/actions/runs/51659868504
- Artifact name: `PAO-1.5.0`
- Artifact ID: `17798102410`
- Build commit: `d782df6eb5ad5f62ea7457d381d2b214278bdf32`
- ZIP: `PAO-1.5.0.zip`
- ZIP SHA-256: `32df2d35bb34236688f4252d5f9433c86d7a16c11757778c0aabd6559985807f`

The ZIP contains `BUILD_MANIFEST.json`. The adjacent checksum file in this directory is for verifying the downloaded ZIP:

```sh
sha256sum -c PAO-1.5.0.zip.sha256
```

GitHub Actions artifacts expire according to the repository's artifact retention policy. This is a development build; it is not a GitHub Release and does not move or create a version tag.
