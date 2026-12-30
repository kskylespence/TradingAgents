import type { Rating } from "@/lib/types";

/** What a rating is called on screen. */
export function ratingLabel(rating: Rating): string {
  return rating === "REVIEW" ? "Needs review" : rating;
}
