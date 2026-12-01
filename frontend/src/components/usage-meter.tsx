export function UsageMeter({ used, limit }: { used: number; limit: number }) {
  return <div className="usage-meter" role="meter" aria-label="Monthly analyses used" aria-valuemin={0} aria-valuemax={limit} aria-valuenow={Math.min(used,limit)} aria-valuetext={`${used} of ${limit} analyses used`}><i style={{width:`${limit > 0 ? Math.min(100, used / limit * 100) : 0}%`}} /></div>;
}
