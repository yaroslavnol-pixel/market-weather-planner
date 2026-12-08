/**
 * Approved asset catalog (docs/PROJECT_SPEC.md). Exactly five symbols; a sixth
 * requires separate owner approval. The backend asset catalog endpoint will be
 * the authoritative source once integrated; this list must stay identical.
 */
export const APPROVED_ASSET_SYMBOLS = ["SPY", "QQQ", "GLD", "TLT", "BTC-USD"] as const;

export type AssetSymbol = (typeof APPROVED_ASSET_SYMBOLS)[number];

/** Portfolio size limits from the approved specification. */
export const PORTFOLIO_SIZE = { min: 3, max: 6 } as const;
