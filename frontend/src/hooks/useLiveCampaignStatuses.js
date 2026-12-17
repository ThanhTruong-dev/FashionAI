import { useEffect, useState } from "react";
import { parseApiDate } from "../utils/formatPrice.js";

const maxTimeoutMs = 2 ** 31 - 1;
const getTimestamp = (value) => value ? parseApiDate(value).getTime() : NaN;
const followsSchedule = (campaign) => campaign.status === "active" && campaign.displayStatus !== "expired";

export function getCampaignStatusAt(campaign, now) {
  const displayStatus = campaign.displayStatus || campaign.status;
  if (!followsSchedule(campaign)) return displayStatus;
  if (getTimestamp(campaign.endDate) <= now) return "expired";

  const startsAt = getTimestamp(campaign.startDate);
  if (!Number.isFinite(startsAt)) return displayStatus;
  return startsAt > now ? "scheduled" : "active";
}

export function getNextCampaignStatusChange(campaigns, now) {
  let next = Infinity;
  for (const campaign of campaigns) {
    if (!followsSchedule(campaign)) continue;
    const endsAt = getTimestamp(campaign.endDate);
    if (endsAt <= now) continue;

    const startsAt = getTimestamp(campaign.startDate);
    if (startsAt > now) next = Math.min(next, startsAt);
    if (endsAt > now) next = Math.min(next, endsAt);
  }
  return next;
}

export default function useLiveCampaignStatuses(campaigns) {
  const [now, setNow] = useState(Date.now);

  useEffect(() => {
    let timeout;
    const updateStatuses = () => {
      window.clearTimeout(timeout);
      const currentTime = Date.now();
      setNow(currentTime);

      const nextChange = getNextCampaignStatusChange(campaigns, currentTime);
      if (Number.isFinite(nextChange)) {
        timeout = window.setTimeout(updateStatuses, Math.min(nextChange - currentTime, maxTimeoutMs));
      }
    };

    const updateOnReturn = () => {
      if (document.visibilityState === "visible") updateStatuses();
    };

    timeout = window.setTimeout(updateStatuses, 0);
    document.addEventListener("visibilitychange", updateOnReturn);
    return () => {
      window.clearTimeout(timeout);
      document.removeEventListener("visibilitychange", updateOnReturn);
    };
  }, [campaigns]);

  return campaigns.map((campaign) => ({ ...campaign, displayStatus: getCampaignStatusAt(campaign, now) }));
}
