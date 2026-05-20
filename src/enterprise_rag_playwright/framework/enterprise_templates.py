from __future__ import annotations

from pathlib import Path


def write_enterprise_ts_utilities(framework_dir: Path) -> list[str]:
    """Create optional API/DB utility templates if they do not exist.

    They are intentionally lightweight. Teams can plug in real VPN-only endpoints,
    service accounts, and DB drivers without changing the RAG repair engine.
    """
    changed: list[str] = []
    utils = framework_dir / 'utils'
    utils.mkdir(parents=True, exist_ok=True)
    api = utils / 'apiClient.ts'
    if not api.exists():
        api.write_text("""import { request, APIRequestContext, expect } from '@playwright/test';

export class ApiClient {
  private context?: APIRequestContext;

  async init(baseURL = process.env.API_BASE_URL || ''): Promise<void> {
    this.context = await request.newContext({ baseURL, extraHTTPHeaders: { Authorization: process.env.API_AUTH_HEADER || '' } });
  }

  async get(path: string) {
    if (!this.context) await this.init();
    return this.context!.get(path);
  }

  async post(path: string, data: unknown) {
    if (!this.context) await this.init();
    return this.context!.post(path, { data });
  }

  async expectStatus(response: { status(): number }, status: number): Promise<void> {
    expect(response.status()).toBe(status);
  }

  async dispose(): Promise<void> {
    await this.context?.dispose();
  }
}
""", encoding='utf-8')
        changed.append(str(api))
    db = utils / 'dbClient.ts'
    if not db.exists():
        db.write_text("""type QueryResult<T = unknown> = { rows?: T[]; recordset?: T[] } | T[];

export class DbClient {
  async query<T = unknown>(sql: string, params: unknown[] = []): Promise<QueryResult<T>> {
    const provider = (process.env.DB_PROVIDER || '').toLowerCase();
    if (!provider) throw new Error('DB_PROVIDER is not configured. Supported examples: postgres, mysql, mssql.');

    if (provider === 'postgres' || provider === 'pg') {
      const pg = await import('pg');
      const client = new pg.Client({ connectionString: process.env.DB_CONNECTION_STRING });
      await client.connect();
      try { return await client.query(sql, params); }
      finally { await client.end(); }
    }

    throw new Error(`DB_PROVIDER ${provider} is not implemented in the template. Add your enterprise driver here.`);
  }
}
""", encoding='utf-8')
        changed.append(str(db))
    instructions = framework_dir / 'AGENTS.md'
    if not instructions.exists():
        instructions.write_text("""# Enterprise Playwright Repair Instructions

- Keep specs as orchestration only: specs call page methods, not locators directly.
- Prefer existing page methods and inline locator properties before creating new code.
- For shadow DOM, prefer Playwright locators/getByRole/getByTestId; avoid XPath.
- For VPN-only apps, reuse authenticated storage state and do not hardcode credentials.
- API and DB checks belong in utility clients and fixtures, not directly inside specs.
""", encoding='utf-8')
        changed.append(str(instructions))
    return changed
