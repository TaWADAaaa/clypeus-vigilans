# Open-source reference review

This project uses public projects as architectural references. It does not copy
source code or rule databases. Each integration must keep its own license and
notices.

| Project | Contribution | Decision for this budget |
| --- | --- | --- |
| [ClamAV](https://docs.clamav.net/) | Signatures, on-demand scanning, signature updates and CLI | Optional on-demand adapter. It is not kept resident because its recommended memory footprint exceeds the target. |
| [YARA](https://yara.readthedocs.io/en/stable/) | Binary and text pattern rules | Candidate next layer. Rules must be reviewed and carry a clear license. |
| [Linux Malware Detect](https://github.com/rfxn/linux-malware-detect) | Signatures, YARA, quarantine and Linux monitoring | Reference for scan scheduling and quarantine flow. It is not treated as a Windows provider. |
| [rkhunter](https://www.rkhunter.dev/) | Occasional Unix rootkit and system-change checks | Manual low-frequency scan, outside the resident sensor. |
| [Armadito AV](https://github.com/armadito/armadito-av) | Modular signatures and cross-platform heuristics | Reference for separating engine, service and UI. |

## Architecture decisions

- The sensor stays outside applications and samples processes and connections.
- The log stores metadata and rotates after four days. It does not copy entire
  files to build the relationship view.
- The local engine produces explainable scores. A finding can be moved to
  quarantine and restored, while permanent deletion remains an explicit action.
- ClamAV and future YARA rules run on demand with file, size and time limits to
  preserve the 670 MB and one-core target.

The build does not download malware samples or execute third-party binaries.
