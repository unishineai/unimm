# Security policy

UniMM 0.1 is a local, experimental MVP. Read the [security model](docs/security.md)
before using a space. A local audit log cannot establish an author's identity,
and a redaction report does not grant permission to publish.

## Reporting a security issue privately

Do not post security reports in public issues, pull requests or discussions.

1. Open [UniShine AI](https://unishineai.com/en/) and select **Contact us**.
   Use the subject `UniMM security report`. In the first email, ask the UniMM
   maintainers how to share details privately. Leave out technical details
   and attachments.
2. Once the maintainers confirm a private channel, send the affected UniMM
   version or commit, operating system, Python version and a minimal
   **fictional** reproduction. Describe the expected boundary, what happened
   and the potential impact.

Use invented identifiers and deliberately invalid test fixtures. Omit real
credentials, user paths, project names, workspace files, transcripts and raw
logs. The project does not guarantee a response time.

If sensitive information may have escaped, stop distributing the affected
exports, restrict their access and follow the owner's incident procedure.
Do not paste credentials or private data into a report.
