# Current Video Search Evaluation

Queries: 50 · Draft-positive queries scored: 40 · Queries without a positive label excluded: 10

Search errors: 0 · Answer errors: 0

Mean search: 21.86 s · Mean answer: 8.93 s · Mean total: 30.79 s

Median total: 29.21 s · 95th percentile total: 44.77 s

Peak PyTorch GPU allocation: search 7.36 GiB · answer 8.93 GiB

**Draft-positive metrics:** hit_rate@1: 0.725, hit_rate@4: 0.900, mrr@4: 0.785, precision@4: 0.281, recall@4: 0.833, ndcg@4: 0.762

These metrics use incomplete draft relevance labels. Unjudged clips are treated as non-relevant, recall counts matching chunks (including overlaps), and answer correctness has not been scored.

Total time includes opening the search engine, transcription, retrieval, answer generation and closing the engine. It excludes UI overhead and indexing.

| Query | Inputs | Draft-positive rank | Answer status | Search | Answer |
| --- | --- | --- | --- | ---: | ---: |
| Q001 | text | 1 | found | 14.02 s | 23.73 s |
| Q011 | video+audio | Not found | found | 21.73 s | 7.46 s |
| Q021 | audio | 1 | found | 16.99 s | 7.74 s |
| Q031 | text+video+audio | Not found | found | 23.54 s | 7.66 s |
| Q041 | text+audio | 2 | found | 16.88 s | 9.20 s |
| Q002 | image | 1 | found | 19.45 s | 8.39 s |
| Q012 | text+image+video | 1 | found | 23.11 s | 8.11 s |
| Q022 | text+image | 4 | found | 18.69 s | 8.30 s |
| Q032 | image+video+audio | 1 | found | 26.59 s | 11.31 s |
| Q042 | image+video | 1 | found | 27.82 s | 9.82 s |
| Q003 | video | 1 | found | 20.54 s | 8.37 s |
| Q013 | text+image+audio | 1 | found | 24.94 s | 11.07 s |
| Q023 | text+video | 1 | found | 18.74 s | 7.36 s |
| Q034 | text | 1 | found | 14.40 s | 8.03 s |
| Q043 | image+audio | 1 | found | 25.27 s | 9.91 s |
| Q004 | audio | 1 | found | 17.43 s | 10.00 s |
| Q014 | text+video+audio | 1 | found | 22.75 s | 7.45 s |
| Q025 | image+video | 2 | found | 32.43 s | 12.72 s |
| Q035 | image | 1 | found | 20.20 s | 9.03 s |
| Q044 | video+audio | 1 | found | 22.91 s | 8.44 s |
| Q005 | text+image | 1 | found | 21.13 s | 8.67 s |
| Q015 | image+video+audio | 1 | found | 27.80 s | 8.38 s |
| Q027 | video+audio | 1 | found | 21.51 s | 7.39 s |
| Q036 | video | 1 | found | 32.69 s | 7.59 s |
| Q045 | text+image+video | 1 | found | 28.90 s | 8.41 s |
| Q006 | text+video | 1 | found | 19.42 s | 7.07 s |
| Q017 | text | 1 | found | 14.75 s | 8.01 s |
| Q028 | text+image+video | 1 | found | 32.28 s | 13.13 s |
| Q037 | audio | 4 | found | 17.12 s | 8.13 s |
| Q046 | text+image+audio | 1 | found | 23.95 s | 9.27 s |
| Q007 | text+audio | 1 | found | 17.05 s | 8.05 s |
| Q018 | image | 3 | found | 21.40 s | 8.91 s |
| Q029 | text+image+audio | 4 | found | 31.43 s | 16.37 s |
| Q038 | text+image | 1 | found | 20.50 s | 8.56 s |
| Q047 | text+video+audio | 1 | found | 21.43 s | 7.27 s |
| Q008 | image+video | 1 | found | 21.99 s | 7.87 s |
| Q019 | video | 3 | found | 20.35 s | 7.19 s |
| Q039 | text+video | Not found | found | 19.47 s | 7.43 s |
| Q048 | image+video+audio | Not found | found | 26.14 s | 8.29 s |
| Q049 | text+image+video+audio | 1 | found | 30.13 s | 8.93 s |
| Q009 | image+audio | Unjudged | insufficient_evidence | 20.61 s | 7.04 s |
| Q010 | text | No positive label | insufficient_evidence | 14.38 s | 5.93 s |
| Q016 | text+image+video+audio | Unjudged | found | 27.58 s | 8.21 s |
| Q020 | text | No positive label | insufficient_evidence | 14.37 s | 5.95 s |
| Q024 | text+audio | Unjudged | found | 16.82 s | 10.07 s |
| Q026 | image+audio | Unjudged | found | 31.16 s | 13.12 s |
| Q030 | text | No positive label | insufficient_evidence | 14.50 s | 6.41 s |
| Q033 | text+image+video+audio | Unjudged | found | 26.71 s | 8.44 s |
| Q040 | text | No positive label | insufficient_evidence | 14.58 s | 6.05 s |
| Q050 | text | No positive label | insufficient_evidence | 14.42 s | 5.99 s |

## Answers

### Q001

**Query:** Where is Japan highlighted on a map?

Japan is highlighted on a map in Candidate [1] and Candidate [3].

- japan_travel.mp4, 15.37 s: The video shows a view of Earth from space zooming in on East Asia, where Japan is outlined in yellow. The map then breaks down Japan into its four main islands, each labeled with their respective names.
- japan_travel.mp4, 888.64 s: The video displays a smartphone screen showing a map application focused on Japan, with various locations marked on the map.

### Q011

**Query:** Find a woman walking down a narrow street.

A woman is seen walking down a narrow street in the first few seconds of the clip.

- portbay_travel.webm, 20.80 s: The video starts with a shot of a woman in a beige coat walking away from the camera down a narrow, cobblestone alleyway.

### Q021

**Query:** Find a woman sitting in a narrow alley.

A woman is seen sitting in a narrow alley.

- stockholm_travel.webm, 150.43 s: A woman wearing a beanie and jacket is sitting on a ledge at the end of a narrow, dimly lit alley.

### Q031

**Query:** Find the moment showing A man in a bathrobe having breakfast.

The man in a bathrobe having breakfast is visible starting around 1.5 seconds into the clip.

- madeira_travel.webm, 53.26 s: A man wearing a white bathrobe and sunglasses is seen sitting at a table on a balcony with a view of the ocean, surrounded by breakfast items.

### Q041

**Query:** Find the moment showing Two presenters smiling on a beach.

Two presenters are seen smiling on a beach in the supplied clips.

- algarve_travel.webm, 6.50 s: A man and a woman are standing close together on a beach, smiling at the camera.
- algarve_travel.webm, 11.90 s: A man and a woman are standing together on a beach, smiling at the camera.

### Q002

**Query:** Match the attached media.

The sumo wrestling match is visible starting around 3 seconds into the clip.

- japan_travel.mp4, 125.16 s: Two sumo wrestlers are shown grappling on a dohyo, with one wrestler's face showing effort and the other's arm wrapped around his shoulder.

### Q012

**Query:** Find a man playing a guitar.

A man playing a guitar is visible in the video.

- portbay_travel.webm, 51.28 s: The video shows a man with a beard playing an acoustic guitar and singing into a microphone.

### Q022

**Query:** Find an animal like the one in the image resting outdoors.

A deer is visible resting outdoors in the park.

- japan_travel.mp4, 661.43 s: A deer is shown grazing on the ground in a park-like setting with trees and people in the background.

### Q032

**Query:** Find a coastal harbor with a boatwake.

A coastal harbor with a boat wake is visible in the video clips.

- madeira_travel.webm, 83.40 s: A jet ski is moving across the water, leaving a clear white wake behind it in a coastal harbor setting.
- madeira_travel.webm, 330.72 s: A yacht is cruising near a rocky shoreline, creating a visible wake in the water.
- portbay_travel.webm, 617.84 s: Multiple boats are navigating the water, each leaving a distinct wake behind them.

### Q042

**Query:** Match the attached media.

The video shows an aerial view of Praia da Cordoama, featuring the dynamic interaction between ocean waves and the sandy shore, with white foam from breaking waves contrasting against golden sand and a steep cliff face on the right.

- algarve_travel.webm, 91.60 s: The video displays an aerial view of Praia da Cordoama, showing the dynamic interaction between ocean waves and the sandy shore, with white foam from breaking waves contrasting against golden sand and a steep cliff face on the right.

### Q003

**Query:** Match the attached media.

The height of Mount Fuji is shown as 3,776 meters (12,388 feet) in the video.

- japan_travel.mp4, 221.73 s: A yellow dotted line indicates the height of the mountain, with a label reading '3,776 m (12,388 ft)'.

### Q013

**Query:** Find the moment showing The words cooking classes on screen.

The text 'COOKING CLASSES' appears on screen in Candidate [1] and Candidate [4].

- portbay_travel.webm, 166.04 s: The text 'COOKING CLASSES' is visible in the bottom left corner of the screen throughout the clip.
- portbay_travel.webm, 165.78 s: The text 'COOKING CLASSES' appears in the bottom left corner of the screen starting around 3.5 seconds into the clip.

### Q023

**Query:** Find a blue tram on a city street.

A blue tram is visible on a city street in the provided video clip.

- stockholm_travel.webm, 388.33 s: A blue tram is seen moving along a track near a pedestrian crossing.

### Q034

**Query:** Find people riding a wicker sled downhill.

People are riding a wicker sled downhill in the video.

- madeira_travel.webm, 218.06 s: Two men are pushing a large wicker sled (toboggan) down a steep street, with a cityscape visible in the background.

### Q043

**Query:** Find a presenter in a white jacket by Coastal Cliffs.

The presenter in a white shirt is visible on the coastal cliffs from the beginning of the clip.

- algarve_travel.webm, 169.56 s: A woman with curly hair, wearing a white shirt and carrying a brown bag, stands on a rocky cliff overlooking the ocean. She gestures with her hands as she speaks, and the background features rugged cliffs and calm waters under a partly cloudy sky.

### Q004

**Query:** Find a chef cooking at a grill.

A chef is cooking at a grill in Candidate [1] and Candidate [2].

- japan_travel.mp4, 326.28 s: A chef in a white uniform and face mask is cooking on a large flat-top grill, using tongs to handle food items while flames flare up.
- japan_travel.mp4, 188.77 s: A person is grilling seafood on a barbecue grill, using tongs to handle food items like scallops and shellfish.

### Q014

**Query:** Find the moment showing A storefront with the words shop's vintage bar.

The storefront with the words 'shop's vintage bar' is visible at the beginning of the clip.

- portbay_travel.webm, 240.32 s: The video shows a building with the sign 'SHOPS VINTAGE BAR ARMAZÉM' prominently displayed.

### Q025

**Query:** Match the attached media.

The ship's masts and rigging are shown in the video.

- stockholm_travel.webm, 507.92 s: The camera pans up to reveal the towering masts and rigging of the ship.

### Q035

**Query:** Match the attached media.

The woman is seen standing on a mountain peak, wearing a beige hoodie and smiling at the camera.

- madeira_travel.webm, 281.24 s: The video shows a woman in a beige hoodie on a mountain peak with a scenic background.

### Q044

**Query:** Find people walking on a beach at sunset.

People are seen walking on the beach in the provided clips.

- algarve_travel.webm, 241.84 s: Silhouettes of people are visible walking along the shoreline.
- algarve_travel.webm, 240.20 s: A couple is clearly seen walking together on the wet sand.

### Q005

**Query:** Where is the cafe COFFEE sign?

The cafe COFFEE sign is visible at the beginning of the clip.

- japan_travel.mp4, 426.06 s: The video starts with a clear shot of a hanging sign that reads 'Cafe COFFEE'.

### Q015

**Query:** Find a person holding a banknote outdoors.

A man is seen holding a 10 euro banknote while riding an escalator outdoors.

- portbay_travel.webm, 47.96 s: The man is clearly visible holding a 10 euro banknote in his hand while on an outdoor escalator.

### Q027

**Query:** Find a city bus painted red.

A red city bus is visible driving past a yellow building.

- stockholm_travel.webm, 922.82 s: A red and white bus with 'airtours' advertisements is seen driving past a yellow building.

### Q036

**Query:** Match the attached media.

The statue of a man wearing a hat and smoking a cigar is visible in the video.

- madeira_travel.webm, 348.28 s: A close-up shot of a statue of a man wearing a hat and smoking a cigar is shown.

### Q045

**Query:** Find a red seafood dish labeled AÇORDA ALGARVIA.

The dish labeled AÇORDA ALGARVIA is visible in the video.

- algarve_travel.webm, 317.76 s: A red seafood dish with the label 'AÇORDA ALGARVIA' is clearly shown in a green bowl.

### Q006

**Query:** Find the red pagoda beside a waterfall.

The red pagoda beside a waterfall is visible throughout the clip.

- japan_travel.mp4, time unavailable: A red pagoda is clearly visible next to a waterfall in the video.

### Q017

**Query:** Find the RITUALS storefront sign.

The RITUALS storefront sign is visible in Candidate [1].

- portbay_travel.webm, 463.10 s: A storefront sign reading 'RITUALS...' is clearly visible in the video.

### Q028

**Query:** Find a woman eating with a spoon in a cafe.

A woman is seen eating with a spoon in a cafe setting.

- stockholm_travel.webm, 998.10 s: The video shows a woman in a black jacket using a spoon to eat a slice of cake in what appears to be a cafe.

### Q037

**Query:** Find two people in a car going through a tunnel.

Two people are visible in a car going through a tunnel in Candidate [4].

- madeira_travel.webm, 415.52 s: A woman and a man are seated in the front seats of a car, driving through a tunnel with yellow lighting.

### Q046

**Query:** Find the moment showing People walking past a market stall.

The couple is seen walking past a market stall selling hats and other items.

- algarve_travel.webm, 393.68 s: A couple is walking hand in hand down a cobblestone street past a market stall displaying hats and other goods.

### Q007

**Query:** Find the moment showing A damaged building in black and white.

A damaged building in black and white is visible at the beginning of the clip.

- japan_travel.mp4, 624.27 s: The video starts with a black and white image of a large, damaged building with rubble around it.

### Q018

**Query:** Match the attached media.

The night aerial view of Porto is shown in the clip.

- portbay_travel.webm, 534.78 s: The video displays a night aerial view of Porto, featuring illuminated buildings and streets, matching the query image.

### Q029

**Query:** Find the moment showing a sign that says meatballs

The sign reading 'Meatballs' is visible in the video clips.

- stockholm_travel.webm, 775.51 s: A large, illuminated sign spelling 'Meatballs' is clearly visible on the wall of the establishment.
- stockholm_travel.webm, 763.21 s: The sign 'Meatballs' is prominently displayed above the menu board.
- stockholm_travel.webm, 14.28 s: The illuminated sign 'Meatballs' is shown above the bar area.

### Q038

**Query:** Find clouds above dark mountains.

Clouds are visible above dark mountains in the supplied clips.

- japan_travel.mp4, 33.83 s: A dark mountain peak is visible rising above a dense layer of white clouds.

### Q047

**Query:** Find the moment showing A woman holding a colorful garment in a store.

The woman is seen holding a colorful garment in a store at the beginning of the clip.

- algarve_travel.webm, 467.00 s: A woman is holding up a patterned dress on a hanger in a clothing store.

### Q008

**Query:** Match the attached media.

The group of hikers is visible walking along the forest path from the beginning of the clip.

- japan_travel.mp4, 721.02 s: The video shows a group of people walking on a dirt path in a forest, matching the query image.

### Q019

**Query:** Match the attached media.

The man in the orange shirt appears on the boat around 2 seconds into the clip.

- portbay_travel.webm, 621.56 s: A man wearing an orange shirt is visible on a boat, speaking to the camera.

### Q039

**Query:** Find a mountain ridge with a walkway and railings.

A mountain ridge with a walkway and railings is visible in the video.

- madeira_travel.webm, 284.92 s: The video shows a mountain ridge with a narrow stone staircase walkway and safety railings along the cliffside.

### Q048

**Query:** Find a man wearing sunglasses in a car.

The man wearing sunglasses is visible in the car at the beginning of the clip.

- madeira_travel.webm, 410.56 s: A man wearing sunglasses is seen sitting in the driver's seat of a car, speaking to the camera.

### Q049

**Query:** Find the moment showing Two people eating outdoors with colorful drinks.

The scene of two people eating outdoors with colorful drinks is visible throughout the clip.

- algarve_travel.webm, 625.04 s: The video shows a man and a woman seated at an outdoor table with colorful cocktails and food. The man gestures while talking, and the woman listens and responds. The setting includes a pool and resort-like background.

### Q009

**Query:** Find a cyclist riding along the coast.

The supplied clips do not show the event.

### Q010

**Query:** Find a giraffe walking through snow.

The supplied clips do not show the event.

### Q016

**Query:** Find the moment showing A bowl of food beside an oven.

A bowl of food is shown beside an oven in the video.

- portbay_travel.webm, 387.94 s: A person is seen holding a bowl of food over an open fire/oven, ladling food into it.

### Q020

**Query:** Find an elephant boarding a passenger airplane.

The supplied clips do not show the event.

### Q024

**Query:** Find footage of royal horse-drawn carriage.

Royal horse-drawn carriages are visible in the courtyard of the Royal Palace.

- stockholm_travel.webm, 269.25 s: Two horse-drawn carriages pulled by horses are moving across a paved courtyard in front of a grand building.
- stockholm_travel.webm, 273.04 s: A horse-drawn carriage is moving slowly across a cobblestone street in front of a large building with a guard nearby.

### Q026

**Query:** Find a cocktail with a large ice cube.

A cocktail with a large ice cube is visible in the video.

- stockholm_travel.webm, 744.58 s: A close-up shot shows a glass containing a clear liquid and a very large, round ice cube floating in it.

### Q030

**Query:** Find a polar bear driving a city bus.

The supplied clips do not show the event.

### Q033

**Query:** Find the moment showing A woman on an exercise bike.

The woman is seen using an elliptical machine, which is a type of exercise bike, from the beginning of the clip until the end.

- madeira_travel.webm, 146.92 s: A woman in a white robe is shown exercising on an elliptical machine.

### Q040

**Query:** Find a submarine flying over a mountain.

The supplied clips do not show the event.

### Q050

**Query:** Find a penguin riding a motorcycle through a desert.

The supplied clips do not show the event.

