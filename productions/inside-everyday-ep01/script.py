SCENES = [
 ("hook", "Open your maps app, and look at that little blue dot! "
          "It knows exactly where you are, down to a few metres! "
          "Nobody typed in your address. "
          "Your phone didn't ask a single person. "
          "So how on Earth does it know? "
          "The answer is wild: thirty satellites, the speed of light, and a correction that only works because Einstein was right!"),
 ("title", "This is Inside Everyday! Today: how your phone knows exactly where you are."),
 ("constellation", "Twenty thousand kilometres above your head, a fleet of satellites is racing around the planet! This is GPS, the Global Positioning System. "
          "Right now, thirty-two of them are on duty. Each one circles the entire Earth twice a day, across six orbits, so wherever you stand, at least four are always overhead!"),
 ("listen", "And here's the first big surprise! "
          "Your phone never talks to these satellites. "
          "Not one word. "
          "GPS works like a lighthouse! "
          "The satellites shout, and your phone just listens. "
          "That's why GPS still works with no signal, in the middle of the ocean, even in airplane mode!"),
 ("message", "So what are they shouting? "
          "Over and over, every satellite repeats one simple message. "
          "It says: this is who I am, this is exactly where I am, and this is exactly what time it is! "
          "That's it! "
          "Position, and time. "
          "Your phone figures out everything else on its own!"),
 ("lightspeed", "That message flies at the speed of light: three hundred thousand kilometres, every single second! "
          "Even that fast, it still takes about seven hundredths of a second to reach you. "
          "Your phone checks the time stamp against the moment the message arrives. "
          "The gap tells it exactly how long the signal was flying! "
          "And time, multiplied by the speed of light, gives you the distance!"),
 ("circles", "Now picture this: you know your distance from one satellite. "
          "But that's not enough! "
          "You could be anywhere on a giant circle. "
          "Add a second satellite, and boom, the circles cross at just two points! "
          "Add a third, and only one point fits all three. "
          "That point is you! "
          "It's called trilateration: finding your position from distances alone!"),
 ("fourth", "In real life, it happens in 3D, with spheres instead of circles. "
          "But there's a catch! "
          "Every satellite carries an atomic clock worth a fortune. "
          "Your phone has a cheap clock that drifts! "
          "And if your clock is wrong, every distance is wrong! "
          "So your phone grabs a fourth satellite. "
          "Four distances solve four unknowns: east and west, north and south, height, and the exact time! "
          "Your phone secretly fixes its own clock, every time it finds you!"),
 ("precision", "Why does time matter so much? "
          "Because light is insanely fast! "
          "Get the clock wrong by just one millionth of a second, and you're off by three hundred metres! "
          "To find you within a few metres, the system needs time accurate to a few billionths of a second. "
          "Scientists put it at twenty to thirty nanoseconds!"),
 ("einstein", "And this is where Einstein steps in! "
          "The satellites race along at almost four kilometres every second! "
          "Special relativity says moving clocks run slow, so they lose about seven microseconds a day. "
          "But up there, gravity is weaker. "
          "And general relativity says clocks in weaker gravity run fast, gaining about forty-five microseconds a day! "
          "Put it together, and the satellite clocks run thirty-eight microseconds a day too fast!"),
 ("drift", "Thirty-eight millionths of a second sounds like nothing, right? "
          "But remember: one microsecond means three hundred metres! "
          "Ignore Einstein, and the error grows by about ten kilometres, every single day! "
          "After one week, your blue dot would be in the wrong city! "
          "So engineers set the satellite clocks to tick slightly slower before launch, and correct for relativity nonstop. "
          "Every time you open your maps, you're using Einstein's theories!"),
 ("assist", "But there's one more problem! "
          "By the time a GPS signal reaches Earth, it's incredibly weak, far weaker than your Wi-Fi. "
          "Walls block it, and tall buildings bounce it, which can throw your dot to the wrong side of the street! "
          "So your phone calls for backup! "
          "It uses nearby Wi-Fi networks and mobile towers for a lightning-fast first guess, and downloads satellite data from the internet instead of waiting for space. "
          "That's why the dot pops up in seconds, even inside a shopping centre!"),
 ("accuracy", "So how accurate is it, really? "
          "Under open sky, top GPS receivers land within about two metres! "
          "Phones are a bit less precise: a few metres. "
          "Between skyscrapers or indoors, the error can jump to tens of metres. "
          "And today, your phone doesn't just listen to GPS! "
          "It also hears Europe's Galileo, Russia's GLONASS, and China's BeiDou, and more satellites means a better fix!"),
 ("privacy", "One last thing, and it's important! "
          "GPS itself never learns where you are, because your phone never transmits to it. "
          "But once your phone knows its position, apps can ask for it, and send it to their servers! "
          "So go to your settings, and check which apps have location access. "
          "The satellites aren't tracking you, but apps can!"),
 ("recap", "So here it is, in three steps! "
          "One: satellites broadcast their position and the exact time. "
          "Two: your phone measures how long each signal took, and turns it into distance. "
          "Three: with four or more distances, it solves your position and the true time, corrected for Einstein! "
          "And all of that happens every second, in the device in your pocket!"),
 ("outro", "Now think about this: what else runs on these clocks? "
          "Banks, power grids and mobile networks all use GPS time! "
          "Drop a comment and tell me which everyday thing you want explained next! "
          "This is Inside Everyday. "
          "Thanks for watching!"),
]
