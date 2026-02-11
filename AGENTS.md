# Content aggregator guidance

- Build an intermediate Flask portfolio project named ReadDesk. Keep runtime infrastructure self-hosted and free of paid service or cloud account requirements.
- Use established libraries under permissive licenses. Keep docs/DEPENDENCIES.md accurate; do not claim a complete transitive audit without resolving and checking the actual environment.
- Do not operate Docker Desktop, run Docker commands/builds, start servers, or launch background workers unless the user explicitly requests execution. Provide commands for the user instead. Previous Docker startup attempts froze their computer.
- Lightweight syntax and pure-function checks are allowed. Do not install dependencies or launch network ingestion during routine verification without an explicit request.
- No worker or scheduler may start during module import or create_app(). The dedicated worker command owns scheduling.
- Treat feed URLs and contents as untrusted. Preserve public-address validation, IP pinning, redirect revalidation, byte limits and escaped/plain-text rendering.
- Keep network fetches outside database transactions. Use per-feed leases and validate the lease token before committing ingestion results.
- Preserve read/bookmark state when refreshing an existing article. Deduplicate per source by canonical article URL.
- Alembic owns runtime schema evolution. Use migrations, not create_all(), for app initialization.
- Keep implemented features separate from future milestones and recorded test execution separate from configured tests.
- Use CRLF for source/docs. Do not alter the sibling Java project as incidental work.
