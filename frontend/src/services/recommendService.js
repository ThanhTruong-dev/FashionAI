import { mockFashionProfile, mockOutfits } from "../mocks/recommend";

import { getDemoSession } from "../mocks/auth";

const delay = (milliseconds) =>
  new Promise((resolve) => setTimeout(resolve, milliseconds));

export async function getFashionProfile() {
  await delay(300);
  const storedProfile = getDemoSession()?.fashionProfile;
  const profile = storedProfile || mockFashionProfile;
  return {
    ...mockFashionProfile,
    ...profile,
    styles: profile.styles || (profile.style ? [profile.style] : mockFashionProfile.styles),
    occasions: profile.occasions || mockFashionProfile.occasions,
    style: profile.styles?.[0] || profile.style || mockFashionProfile.style,
  };
}

export async function getRecommendations(input) {
  // TODO: Replace with POST /api/recommendations using FormData.
  await delay(1500);
  const profile = await getFashionProfile();
  return {
    criteria: {
      ...input,
      height: profile.height,
      weight: profile.weight,
    },
    outfits: mockOutfits.slice(0, input.topN),
  };
}
