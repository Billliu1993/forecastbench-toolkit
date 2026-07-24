# Publish immutable GitHub releases

Supported toolkit versions use exact `vX.Y.Z` Git tags with corresponding GitHub Releases, and repository release immutability is enabled before the first release. This prevents a published version from being silently moved or replaced, at the cost of requiring a new version to correct any release mistake; floating tags and branches are not supported installation targets.
