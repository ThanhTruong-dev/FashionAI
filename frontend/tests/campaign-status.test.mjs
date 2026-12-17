import assert from "node:assert/strict";
import test from "node:test";
import {
  getCampaignStatusAt,
  getNextCampaignStatusChange,
} from "../src/hooks/useLiveCampaignStatuses.js";

const start = Date.parse("2026-12-17T09:00:00Z");
const end = Date.parse("2026-12-17T10:00:00Z");
const campaign = {
  status: "active",
  displayStatus: "scheduled",
  startDate: "2026-12-17T16:00:00+07:00",
  endDate: "2026-12-17T10:00:00",
};

test("a campaign becomes active at the start and expires at the exact end time", () => {
  assert.equal(getCampaignStatusAt(campaign, start - 1), "scheduled");
  assert.equal(getCampaignStatusAt(campaign, start), "active");
  assert.equal(getCampaignStatusAt(campaign, end - 1), "active");
  assert.equal(getCampaignStatusAt(campaign, end), "expired");
});

test("expired and unpaid statuses from the server are preserved", () => {
  assert.equal(getCampaignStatusAt({ ...campaign, displayStatus: "expired" }, start), "expired");
  assert.equal(getCampaignStatusAt({ ...campaign, status: "pending_payment", displayStatus: null }, end), "pending_payment");
  assert.equal(getCampaignStatusAt({ ...campaign, status: "completed", displayStatus: null }, end), "completed");
});

test("the next status update is due at the nearest remaining campaign boundary", () => {
  const later = {
    status: "active",
    startDate: "2026-12-17T11:00:00Z",
    endDate: "2026-12-17T12:00:00Z",
  };
  const nextStart = Date.parse(later.startDate);
  const nextEnd = Date.parse(later.endDate);
  const campaigns = [later, campaign, { ...campaign, status: "draft" }];
  assert.equal(getNextCampaignStatusChange(campaigns, start - 1), start);
  assert.equal(getNextCampaignStatusChange(campaigns, start), end);
  assert.equal(getNextCampaignStatusChange(campaigns, end), nextStart);
  assert.equal(getNextCampaignStatusChange(campaigns, nextEnd), Infinity);
});
