import { Link } from "react-router-dom";
import formatPrice from "../../utils/formatPrice";

export default function FeaturedOutfitCard({ outfit }) {
  return (
    <div className="bg-white rounded-2xl overflow-hidden shadow-sm border border-gray-100 hover:shadow-md transition">
      <div className="h-64 bg-gray-200 relative">
        <img src={outfit.image} alt={outfit.alt} className="w-full h-full object-cover" />
        <span className="absolute top-3 left-3 bg-white/80 backdrop-blur-md text-xs font-semibold px-2.5 py-1 rounded-full text-gray-700">
          {outfit.tag}
        </span>
      </div>
      <div className="p-5 space-y-3">
        <h3 className="font-bold text-gray-900 text-lg">{outfit.title}</h3>
        <p className="text-xs text-gray-500">{outfit.description}</p>
        <div className="flex justify-between items-center pt-2">
          <span className="font-extrabold text-pink-600 text-lg">{formatPrice(outfit.price)}</span>
          <Link to="/community" className="px-3 py-1.5 text-xs bg-gray-900 hover:bg-gray-800 text-white font-medium rounded-lg transition">
            Khám phá outfit
          </Link>
        </div>
      </div>
    </div>
  );
}
