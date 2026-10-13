import { mockFashionProfile, mockOutfits } from "../mocks/recommend";

const delay = (milliseconds) =>
  new Promise((resolve) => setTimeout(resolve, milliseconds));

export async function getFashionProfile() {
  await delay(300);
  return { ...mockFashionProfile };
}

export async function getRecommendations(input) {
  // TODO: Replace with POST /api/recommendations using FormData.
  await delay(1500);
  return {
    criteria: {
      ...input,
      height: mockFashionProfile.height,
      weight: mockFashionProfile.weight,
    },
    outfits: mockOutfits.slice(0, input.topN),
  };
}
