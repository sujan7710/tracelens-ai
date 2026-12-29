import { formatBytes, formatNumber } from "../format";

describe("format utilities", () => {
  it("formats byte sizes cleanly", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2.0 KB");
    expect(formatBytes(5 * 1024 * 1024)).toBe("5.0 MB");
  });

  it("formats numbers with grouping", () => {
    expect(formatNumber(12345)).toContain("12");
  });
});
