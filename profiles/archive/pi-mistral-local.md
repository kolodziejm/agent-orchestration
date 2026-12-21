# Mistral 5 Nano on oMLX

Pi uses this profile as a save-subscription preset. It does not install a Pi launcher. OMP uses the same profile to generate an isolated, fully local bundle.

Register provider `omlx` separately in the host, using OpenAI Chat Completions at
`http://127.0.0.1:8000/v1`. The ID must match `NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp`.
Resolve authentication on the Mac. Keep secrets out of generated files and source control.
Start with a 65,536 token context and low reasoning. Check the actual request in the host.

The preset routes worker, validator and explorer locally. The reviewer and other roles
keep the current host selection. The full standalone bundle sets all roles to Mistral.
Model routing does not restrict host tools or their network access.
