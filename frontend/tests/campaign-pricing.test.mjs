import assert from "node:assert/strict";
import test from "node:test";
import { calculateCampaignPrice } from "../src/utils/campaignPricing.js";

test("calculateCampaignPrice calculates 10k / 20k / 30k per day accurately", () => {
  const std = calculateCampaignPrice("2026-11-22", "2026-11-22", "Standard");
  assert.equal(std.days, 1);
  assert.equal(std.dailyRate, 10000);
  assert.equal(std.totalAmount, 10000);

  const pro = calculateCampaignPrice("2026-11-22", "2026-11-24", "Pro");
  assert.equal(pro.days, 3);
  assert.equal(pro.dailyRate, 20000);
  assert.equal(pro.totalAmount, 60000);

  const prem = calculateCampaignPrice("2026-11-22", "2026-11-28", "Premium");
  assert.equal(prem.days, 7);
  assert.equal(prem.dailyRate, 30000);
  assert.equal(prem.totalAmount, 210000);
});

test("calculateCampaignPrice handles invalid or missing date range safely", () => {
  assert.equal(calculateCampaignPrice("", "", "Standard").totalAmount, 0);
  assert.equal(calculateCampaignPrice("2026-11-25", "2026-11-22", "Pro").days, 0);
});
