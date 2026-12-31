# ResolveAI 0.20 release guide

## Choose a demo format

| Audience | Option | What runs |
|---|---|---|
| Recruiter opening a file | Open demo/index.html in a browser | Interactive timing example, screenshots and original fictional PDF. No server or login. |
| Interview screen share | Run the full stack locally using [deployment.md](deployment.md) | OCR, search, database, case workflow, review and export |
| Public portfolio | Publish only a copy of demo/index.html as a static index page | Same limited walkthrough. No database, tokens, accounts or API required. |
| Hosted application | Defer public access | The full app needs isolated file processing, durable secrets, TLS, storage quotas, backups and access review before external use. |

The release does not publish a site. The standalone HTML contains the sample report and screenshots. Review them before sharing. To rebuild from the included examples, install requirements and run `python build_demo.py`. Only use the supplied synthetic examples when publishing.

## 90-second interview demo

1. Start with the invoice and the two-day gap between delivery and complaint. Explain why the refusal needs a second look.
2. Move the slider to 17 December. Count delivery as day one. The deadline shifts to 16 December and the finding changes. Restore the original dates.
3. Open Review options. Show the human decision point and download the original PDF. Explain that the example does not change a stored decision.
4. Switch to Performance. A returned passage and a verified answer are separate measurements. Mention that hybrid Precision@1 improved from 56% to 64% on 25 synthetic questions while Recall@3 fell from 82% to 78%.

## Local Git release

The source ZIP includes a complete Git bundle under release/ for offline transfer. Open a terminal inside the extracted ResolveAI-Phase20 folder. To restore the committed source in a new sibling directory, run

```bash
git clone release/ResolveAI.bundle ../ResolveAI-release
cd ../ResolveAI-release
git remote remove origin
git status --short
git tag --list
```

The removed remote is the local bundle path in this new clone. The working tree should be clean and the v0.20.0 tag should appear. Use the original extracted folder for local Docker instructions or use this clone. Do not start both. Keep .fresh-password in your private installation if reusing an isolated volume. Never commit it.

## Optional GitHub publication

Only run these steps if you decide to publish. They require GitHub CLI and permissions to create a repository and push workflow files. In the restored clone, check the active account and tracked files. Authenticate with gh auth login if needed. Never paste credentials into chat.

```bash
gh auth status
git ls-files
git status --short
```

The following command creates a new **private** repository in the signed-in account and pushes main. Review the account and ensure you want to upload the source and included examples before executing. If a repository with the same name already exists, stop and select a different name. Do not overwrite an existing remote.

```bash
gh repo create ResolveAI --private --source=. --remote=origin --push
gh run list --workflow ci.yml --limit 3
```

Open the repository Actions tab and select the run for the pushed commit. Confirm that the image builds, readiness passes, tests complete and the benchmark artifact is present. If a job fails, inspect its log before tagging the remote release. To publish the local tag after verification, run `git push origin v0.20.0`. The current push workflow also runs on tag pushes. No automatic production deployment is configured.
