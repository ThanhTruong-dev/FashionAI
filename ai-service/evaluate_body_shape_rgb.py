"""Audit existing labels / prepare pending capture review / score saved v2 RGB results.

No model inference, training, image generation, automatic truth labels or dataset edits.
"""
import argparse
import json
from pathlib import Path

from app.data_prep.body_shape_dataset import DEFAULT_DATASET
from app.validation.body_shape_rgb_evaluation import (
    RUN, audit_registry, prepare_review, score_saved_results, write_report,
)
from app.validation.quality_assessment import (
    compare_human_references, prepare_comparison, prepare_reference_form,
    save_report as save_assessment_report, score_human_references, score_recommendations,
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    audit = commands.add_parser('audit', help='Read trusted registry availability and saved historical metrics')
    audit.add_argument('--dataset', type=Path, default=DEFAULT_DATASET)
    audit.add_argument('--baseline', type=Path, default=RUN)
    audit.add_argument('--output', type=Path, required=True)
    review = commands.add_parser('prepare-review', help='Create checksum-bound pending review; never infer truth labels')
    review.add_argument('--results', type=Path, required=True)
    review.add_argument('--output', type=Path, required=True)
    score = commands.add_parser('score', help='Only verified real registry labels may produce accuracy')
    score.add_argument('--results', type=Path, required=True)
    score.add_argument('--review', type=Path, required=True)
    score.add_argument('--dataset', type=Path, default=DEFAULT_DATASET)
    score.add_argument('--splits', type=Path)
    score.add_argument('--output', type=Path, required=True)
    ref = commands.add_parser('reference-form', help='Collect real RGB human references BEFORE seeing predictions; labels start empty')
    ref.add_argument('--image', type=Path, action='append', required=True)
    ref.add_argument('--output', type=Path, required=True, help='New folder for a reference-only HTML form')
    refscore = commands.add_parser('score-reference', help='Agreement with human-supplied references, NOT verified anatomy accuracy')
    refscore.add_argument('--results', type=Path, required=True)
    refscore.add_argument('--references', type=Path, required=True)
    refscore.add_argument('--output', type=Path, required=True)
    compare = commands.add_parser('prepare-comparison', help='Same-image/context A/B form for manual Top10 ratings')
    compare.add_argument('--before', type=Path, required=True)
    compare.add_argument('--after', type=Path, required=True)
    compare.add_argument('--references', type=Path)
    compare.add_argument('--output', type=Path, required=True, help='New folder for comparison JSON + A/B HTML + blank ratings')
    ratings = commands.add_parser('score-recommendations', help='Aggregate only entered human scores; blank is NOT zero')
    ratings.add_argument('--comparison', type=Path, required=True)
    ratings.add_argument('--ratings', type=Path, action='append', required=True)
    ratings.add_argument('--output', type=Path, required=True)
    refcompare = commands.add_parser('compare-reference', help='Compare body-label agreement on exactly the same image/context cohort')
    refcompare.add_argument('--before', type=Path, required=True)
    refcompare.add_argument('--after', type=Path, required=True)
    refcompare.add_argument('--references', type=Path, required=True)
    refcompare.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'reference-form':
            result = prepare_reference_form(args.image, args.output)
        elif args.command == 'score-reference':
            result = score_human_references(args.results, args.references)
            save_assessment_report(args.output, result)
        elif args.command == 'prepare-comparison':
            result = prepare_comparison(args.before, args.after, args.output, args.references)
        elif args.command == 'score-recommendations':
            result = score_recommendations(args.comparison, args.ratings)
            save_assessment_report(args.output, result)
        elif args.command == 'compare-reference':
            result = compare_human_references(args.before, args.after, args.references)
            save_assessment_report(args.output, result)
        elif args.command == 'prepare-review':
            result = prepare_review(args.results, args.output)
        else:
            result = (audit_registry(args.dataset, args.baseline) if args.command == 'audit' else
                      score_saved_results(args.results, args.review, args.dataset, args.splits))
            write_report(args.output, result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print('Output:', args.output.resolve())
    except (ValueError, OSError, TypeError, KeyError) as exc:
        parser.exit(1, f'Error: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
