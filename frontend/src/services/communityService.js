import { mockCommunityPosts, communityCreators } from "../mocks/communityData";

const mockDataSource = {
  async getCommunityData() {
    await new Promise((resolve) => setTimeout(resolve, 180));
    return {
      posts: mockCommunityPosts,
      creators: communityCreators,
    };
  },
};

export async function getCommunityData() {
  const dataSource = import.meta.env.VITE_COMMUNITY_DATA_SOURCE || "mock";
  if (dataSource !== "mock") {
    throw new Error(
      `Nguồn dữ liệu cộng đồng "${dataSource}" chưa được cấu hình.`,
    );
  }
  return mockDataSource.getCommunityData();
}
