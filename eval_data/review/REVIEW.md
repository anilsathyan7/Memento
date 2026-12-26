# Qrels Review

The judgments in `../qrels.csv` are a draft based on sampled frames from the original videos. The intervals are approximate and conservative, not exact shot boundaries or a complete catalogue of every relevant moment. The contact sheets in `evidence/` show the frames examined around the original reference anchors. The short clips below start two seconds before the anchor, so the anchor appears at 00:02 in each clip.

The user confirmed Q010, Q020, Q030, Q040 and Q050 have no matching event in the five source videos. Their retrieved candidates are marked non-relevant; this confirmation is recorded in the `no_match` column of `../queries.csv`. Other queries' unlabelled segments remain unjudged.

The draft judgments mainly start from query references, so this is not an unbiased or exhaustive pool. Before comparing models with precision, recall, or ranked metrics, review additional retrieved candidates across all configurations and search for other relevant intervals across the five videos. Exact-reference image and video queries are also easier than independent examples.

The assistant also reviewed four sampled frames per candidate and recorded 26 additional, provisional judgments in [assistant_sampled_judgments.csv](assistant_sampled_judgments.csv), with [contact sheets](evidence/assistant_sheets/). These judgments are separate from the user's decisions and should be checked against the full clips, especially when relevance depends on event duration or audio.

## Additional reviewed intervals

- Q001: Japan, 346.88–356.11 s is clearly relevant (1): the user confirmed Japan is highlighted on a map.
- Q001: Japan, 888.64–892.86 s is weakly relevant (2): the user noted that the map is on a phone.
- Q001: Japan, 144.59–153.52 s is clearly relevant (1), as confirmed by the user.
- Q002: Japan, 368.89–374.14 s is not relevant (0) to the reference image, as confirmed by the user.
- Q002: Madeira, 299.28–302.32 s is not relevant (0) to the reference image, as confirmed by the user.
- Q002: Japan, 159.88–163.81 s is not relevant (0) to the reference image, as confirmed by the user.
- Q003: Japan, 242.58–246.13 s is weakly relevant (2) to the reference video, as judged by the user.
- Q003: Japan, 753.37–760.46 s is weakly relevant (2) to the reference video, as judged by the user.
- Q004: Japan, 185.87–190.36 s is relevant to the chef-cooking-at-a-grill query, as confirmed by the user.
- Q004: Algarve, 299.92–303.60 s is relevant to the chef-cooking-at-a-grill query, as confirmed by the user.
- Q004: Porto, 166.04–169.40 s is not relevant (0) to the chef-cooking-at-a-grill query, as confirmed by the user.
- Q005: Stockholm, 91.96–96.50 s is weakly relevant (2), following the user's instruction because the exact reference sign is visible in the first retrieved clip.
- Q009: Japan, 836.50–842.50 s is not relevant to the cyclist query: the user confirmed the person is walking and no bicycle is visible ([clip](clips/Q009.mp4)). This judgment applies only to the reviewed interval.
- Q009: Madeira, 552.52–556.88 s is clearly relevant to the cyclist query, as confirmed by the user. Both saved answers reported that the supplied clips did not show the event, despite this relevant candidate.
- Q010: Madeira, 210.36–213.52 s is not relevant to the giraffe-in-snow query, as confirmed by the user.
- Q010: Stockholm, 852.42–856.64 s is not relevant to the giraffe-in-snow query, as confirmed by the user.
- Q010: Stockholm, 800.45–803.84 s is not relevant to the giraffe-in-snow query, as confirmed by the user. All four retrieved candidates have non-relevant judgments. The original answer reported insufficient evidence, while the reranked answer incorrectly claimed to see a giraffe.
- Q011: Porto, 20.80–25.04 s is relevant to the woman-walking-down-a-narrow-street query, as confirmed by the user. Both answer versions cited this clip.
- Q022: Japan, 661.43–667.95 s is weakly relevant (2), as judged by the user.
- Q022: Stockholm, 625.47–630.56 s is clearly relevant (1): the user confirmed the animal has antlers like the reference image. The reranked answer reported insufficient evidence despite this relevant candidate.
- Q027: Stockholm, 920.32–924.79 s is clearly relevant (1) to the red-city-bus query, as confirmed by the user. Both answer versions cited this clip.
- Q039: Madeira, 284.92–288.72 s is clearly relevant (1) to the mountain-ridge walkway query, as confirmed by the user. Both answer versions cited this clip.
- Q048: Madeira, 410.56–414.52 s is weakly relevant (2), as judged by the user. Both answer versions cited this clip.
- Q048: Madeira, 419.60–423.68 s is clearly relevant (1), as judged by the user, who considered it more relevant than the earlier clip. The reranked answer cited it.
- Q031: Madeira, 51.76–55.16 s is weakly relevant (2), as confirmed by the user. The original answer cited this clip.
- Q031: Porto, 305.16–309.52 s is clearly relevant (1), as confirmed by the user, who judged it more relevant than the Madeira clip. The reranked answer cited this clip.
- Q020: Madeira, 14.88–18.36 s is not relevant to the elephant-boarding-an-airplane query, as confirmed by the user.
- Q020: Japan, 528.91–534.68 s is not relevant to the elephant-boarding-an-airplane query, as confirmed by the user.
- Q016: Porto, 386.77–392.77 s is clearly relevant: the user confirmed that the cooking setup counts as an oven for this query ([clip](clips/Q016.mp4)).
- Q024: Stockholm, 267.77–273.77 s is clearly relevant: the user confirmed that the horse-drawn carriages match the royal-carriage query ([clip](clips/Q024.mp4)).
- Q026: Stockholm, 742.57–748.57 s is clearly relevant: the user confirmed the cocktail matches the large-ice-cube query ([clip](clips/Q026.mp4)).
- Q033: Madeira, 148.21–154.21 s is clearly relevant: the user confirmed the woman is using an exercise bike ([clip](clips/Q033.mp4)).
- Q038: Madeira, 478.66–484.66 s is clearly relevant: the user confirmed the reference matches clouds above dark mountains ([clip](clips/Q038.mp4)).
- Q037: Madeira, 410.56–414.52 s is weakly relevant (2): the user confirmed the people are barely visible in the car. This adds the adjacent clip to the known relevant interval.
- Q012: Porto, 118.75–119.25 s is another man playing guitar ([frames](evidence/q012_additional_guitar.jpg)). Porto, 123.64–127.04 s shows a violinist and then buildings rather than a guitarist ([violin frames](evidence/q012_violin_4fps.jpg), [tail frames](evidence/q012_violin_tail.jpg)); it is a draft non-relevant interval for this query.
- Q038: Madeira, 471.50–473.50 s shows clouds around dark mountain slopes ([frame](evidence/q038_additional_mountains.jpg)).
- Q003: Japan, 218.00–222.62 s extends the same Mount Fuji and lake scene as the original interval ([frames](evidence/q003_extra_fuji.jpg)).
- Q025: Stockholm, 498.00–503.00 s shows more views of the Vasa ship ([frames](evidence/q025_extra_ship.jpg)).
- Q031: Madeira, 56.00–57.50 s shows the man in a robe at a breakfast table on a balcony ([frames](evidence/q031_extra_breakfast.jpg)).
- Q041: Algarve, 5.50–7.00 s shows the two presenters smiling on a beach ([frames](evidence/q041_extra_presenters.jpg)).

## Non-relevant examples for no-match queries

These examples show individual reviewed intervals; the user also confirmed that these five queries have no match in the collection.

- Q010: Stockholm, 40.173–44.228 s shows reindeer and a snowmobile rather than a giraffe ([frames](evidence/Q010_negative.jpg)).
- Q020: Madeira, 18.36–22.56 s shows a plane, coast and map, without an elephant boarding ([frames](evidence/Q020_negative.jpg)).
- Q030: Stockholm, 940.356–943.926 s shows a bus in an article, without a polar bear driver ([frames](evidence/Q030_negative.jpg)).
- Q040: Japan, 33.534–36.720 s shows Mount Fuji and clouds, without a flying submarine ([frames](evidence/Q040_negative.jpg)).
- Q050: Madeira, 552.52–556.88 s shows a cyclist and mountain path, without a penguin on a motorcycle ([frames](evidence/Q050_negative.jpg)).
