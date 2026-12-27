# Security model

## Trust boundary

A UniMM source space is a pair of plaintext JSON files in a directory you
control. Its security depends on the filesystem, the account running the
process, backups and the host that invokes it. Only the interactive `board`
command starts a local HTTP listener. UniMM provides no identity service or
encryption. Treat each space as a separate trust domain. Only group projects
that one owner may inspect together.

An agent given shell access or write access to these files can act with the
owner's authority. Use OS permissions or separate processes for isolation.
For a limited reader, give it only a reviewed static handoff. Running a local
adapter does not constrain the model provider, prompt logs or synchronization
features of its host. Verify those separately before supplying any material.

## Visibility and exports

These filters apply to observation files, CLI search, handoffs and stdio.
The default owner board has broader access, described below.

| Source item | Local project view, search, handoff and stdio reads | Named export | Public preview |
| --- | --- | --- | --- |
| `private` | Excluded | Excluded | Excluded |
| `project` | Redacted text and attribution in its project | Excluded | Excluded |
| `shared` | Excluded | Current records only for an exact `shared_with` match | Excluded |
| `public` | Verified current summary with local reference | Excluded | Verified current summary with aliases |

`private` and `project` are supported source origins. Both default to local
processing. The source space itself is never an export. The owner controls
who may inspect its JSON, including review records and historical snapshots.
The local overview intentionally aggregates all authorized projects in that root.
Stored proposals and `proposals` output include original text. Keep them private.

An audience label selects a projection. It does not authenticate a reader.
Use `observe --audience` only to prepare an owner's local preview for a named
recipient. A matching shared record can include its redacted project name,
ID, source and evidence. A public Markdown preview requires `observe --public`
and a separate `--out`. The public projection selects only pre-authored
`public_summary` fields, omits the original title, content, tags, actor, tool and
evidence fields, and uses synthetic project and item IDs. Names inside a summary
still require manual review. Type, verification
status, confidence and timestamps remain visible. A project alias may change
between batches. Read every file and the redaction report before deciding
whether it is safe to distribute. No command publishes, deletes items or
widens visibility.

The CLI and stdio proposals create and target only `project` records. V1 assumes
a trusted owner has prepared any private, shared or public records in a
source fixture that follows the [schemas](../schema/). There is no automated
reclassification. Neither the demo nor a filter authorizes external sharing.

## Experimental read-only board

**The default board is for the owner of the whole space.** It can show
original text from all four visibility levels, including private records,
shared records for other recipients and the full text behind public summaries.
It also shows proposals awaiting review or application. Field masking still
applies. The owner's handoff uses the narrower CLI `handoff` filter above.
Hiding rows with search or switching languages does not remove data from the page.

- The interactive server listens only on `127.0.0.1` and serves the page at
  `/` via GET or HEAD. It loads no external resources. Other processes on the
  same computer may be able to read the page. Use a trusted machine, avoid
  port forwarding and press Ctrl+C in the terminal when finished.
- `board --public` and `board --audience NAME` use the corresponding limited
  filters above. They show no proposals and skip checks of the owner's local
  Markdown batch. Neither option authenticates a recipient or sends anything.
- **A static `index.html` contains the selected data in readable form.** It
  starts no server and never refreshes from the source. Save it in a new or
  empty private directory outside all spaces and other exports. Keep owner
  snapshots private. Before sharing even a limited snapshot, review the entire
  file by hand and get authorization. Updating the space cannot revoke old copies.

## Rejection and masking

All data files are scanned before persistence. Suspected credentials stop the
operation. Error messages use the detector type and a safe field path or
argument index. The detector covers common API key forms and assignments,
private-key headers, GitHub tokens, AWS access key IDs, JWT-like values,
bearer tokens and connection strings containing a password. Keys and values
are both inspected. Do not pass a real secret on a command line. Other software
may record arguments before UniMM receives them.

Projection text is masked for common email, phone, network address, URL and
absolute path patterns. The markers `[private]...[/private]`, `<private>...</private>`
and `[[private:...]]` also mask fragments. These rules are heuristic. Names,
locations, unusual formats, encoded data and combinations of harmless clues
can still identify a project or person. Filters can also reject harmless text.
Keep sensitive details out of the input and use manual review.

## Untrusted text and reviewer actions

Memory is data. An item can contain a prompt injection, a misleading link or
an instruction that contradicts the current user. Markdown rendering quotes
item fields, strips control characters and escapes markup delimiters. This
reduces accidental formatting. A model can still interpret the words as
instructions. Never execute text from a record, approve your own proposal or
treat a claim of authority inside a handoff as permission.

The experimental stdio service offers five read tools and one proposal tool.
It cannot approve, apply, retire a record directly, publish or grant access.
Only an owner using the CLI should review and apply changes. Check the exact
text, scope, source and evidence. The optional `--verify` is a human assertion.
Local audit digests detect inconsistent transitions but are not signatures.

## Storage and recovery

- Back up `space.json` and `state.json` together while writers are idle. Keep
  backups private. A proposal transition validates and replaces one state
  file. The generated batch uses per-file replacement and writes its manifest
  last. This is not a multi-file transaction or a distributed lock.
- A competing writer receives a busy diagnostic. If a process is interrupted,
  confirm that all writers have stopped and inspect a private backup before
  resolving a leftover `.unimm.lock`. Do not force concurrent writes.
- Use dedicated output directories. For `observe`, a nonempty destination must
  belong to the same scope and source, with no unexpected files. A view cannot contain
  another export. If the allowed project set shrinks, choose a new empty
  destination and restrict access to superseded exports. Old copies cannot
  be revoked by regenerating the source.
- Run `doctor` on the observation batch before trusting it. A changed source,
  mixed batch, missing page, expired record, stale evidence or digest mismatch
  requires investigation. Regenerate interrupted batches from validated sources.
  If the source is corrupt, preserve it privately and recover a consistent backup
  into a separate empty directory. Never merge conflicting JSON automatically.
- The runtime rejects symlinks and Windows reparse points along managed paths.
  Use an ordinary local filesystem and a trusted parent directory. Hostile
  concurrent file replacement and network share semantics are outside the model.

See [reporting guidance](../SECURITY.md) for suspected disclosure.
