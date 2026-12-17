# GlobalAirBench V2 | Part 2 – EDA

**English speaker script · 13 slides · target 7:01**

Read the plain text aloud. Use the **Right Arrow** for **CLICK** and **NEXT**. Click numbers start over on each slide. **AUTO** plays by itself. Use the times to guide your practice. Speak slowly, and leave time for the audience to look at each chart.

## 1. Exploratory Data Analysis | 00:00–00:28

In this part, we’ll explore the air quality data in GlobalAirBench. First, I’ll show where the data come from and how we match station readings with weather data. Then we’ll look at where and when we have data, how PM2.5 varies across places and times of year, and how often we see very high readings.

**NEXT → Slide 2.**

## 2. The OpenAQ station network | 00:28–00:53

**AUTO ON ENTRY · Speak while the globe rotates for about 13 seconds.**

Each dot is a place where we have air readings. There are 457 stations at 456 locations across six continents. Two stations in Quito share one spot.

**CLICK 1 · When the globe stops, show the Warsaw label.**

Let’s look at this station in Warsaw, Poland.

**NEXT → Slide 3.**

## 3. What a station record contains | 00:53–01:35

**CLICK 1 · Longitude line and card.**

Longitude tells us how far east or west the station is.

**CLICK 2 · Latitude line and card.**

Latitude tells us how far north or south it is. Together, they show us where the station is.

**CLICK 3 · Show the station and its ID.**

This ID tells us which station took the reading.

**CLICK 4 · UTC timestamp.**

The UTC timestamp tells us when the station took the readings.

**CLICK 5 · Let both sliders finish, about 2–3 seconds.**

Here, PM2.5 was 59.3 and PM10 was 73.4. Both are in micrograms per cubic meter.

**CLICK 6 · Show the note on station coverage.**

Stations give us readings at specific spots. ERA5 gives us weather data for the area around them.

**NEXT → Slide 4.**

## 4. The global ERA5 grid | 01:35–02:01

**CLICK 1 · Start the grid animation. Speak while it plays for about 8 seconds.**

ERA5 uses a grid that covers the whole Earth. The lines are a quarter of a degree apart.

**CLICK 2 · When the globe stops, show the Warsaw grid label.**

Here’s the grid point near our Warsaw station. We use the weather from this point with the air readings from the station.

**NEXT → Slide 5.**

## 5. The ten ERA5 fields | 02:01–02:45

**For each click, speak as the motion plays. Wait for each animation to fade before you click again.**

**CLICK 1 · Temperature.** This shows how warm the air is.

**CLICK 2 · Humidity.** This shows how much water is in the air.

**CLICK 3 · Wind speed.** Here’s how fast the wind blows.

**CLICK 4 · Wind direction.** And here’s where it blows from.

**CLICK 5 · Boundary layer.** This tells us how high air mixes near the ground.

**CLICK 6 · Precipitation.** This tells us how much rain fell.

**CLICK 7 · Pressure.** Here we have air pressure.

**CLICK 8 · Solar radiation.** This shows how much energy from the sun reaches the ground.

**CLICK 9 · Cloud cover.** This tells us how much of the sky is cloudy.

**CLICK 10 · Elevation.** Finally, we have the height of the ground.

**NEXT → Slide 6 after the last animation fades.**

## 6. One ERA5 cell near Warsaw | 02:45–03:17

**AUTO ON ENTRY · Speak over the Earth Zoom. Wait for the orange OpenAQ marker, about 7 seconds.**

Now we’re getting closer to Warsaw. When the zoom stops, the orange dot shows the OpenAQ station.

**CLICK 1 · Let the outline close and the 31 km² label appear.**

The square shows an area of 31 square kilometers around it.

**CLICK 2 · Longitude, then latitude.**

These lines mark the ERA5 grid point.

**CLICK 3 · Tilt into 3D. Wait about 2 seconds for the atmospheric column.**

Now let’s look at the air above this area.

**NEXT → Slide 7 once the tilt settles.**

## 7. The 137 vertical levels | 03:17–03:49

**CLICK 1 · Ruler and surface layer.**

ERA5 has 137 levels from the ground up. We show four heights here. Near the ground, we look at things like temperature and wind.

**CLICK 2 · Middle troposphere.**

Higher up, we can see where clouds and rain form.

**CLICK 3 · Upper troposphere.**

Here we find some very fast winds.

**CLICK 4 · Model top.**

The top of the model is about 80 kilometers above the ground.

**NEXT → Slide 8. Let the Morph finish.**

## 8. Observations at different heights | 03:49–04:18

**AUTO ON ENTRY · After Morph, the surface and 0 m marker appear.**

Stations and ships take readings close to land or sea level.

**CLICK 1 · 4 km and weather balloon.**

A weather balloon takes readings as it rises. It measures things like temperature and moisture.

**CLICK 2 · 11 km and aircraft.**

Planes can measure wind and temperature high up.

**CLICK 3 · 80+ km marker and satellite.**

Satellites look down from space. They can track clouds over a wide area.

**NEXT → Slide 9.**

## 9. How ERA5 combines the observations | 04:18–04:54

**CLICK 1 · Show where the readings come from.**

ERA5 uses readings from different places and times.

**CLICK 2 · Show the first forecast.**

It starts with a forecast. Here, the forecast says 11.4 degrees.

**CLICK 3 · Compare and adjust.**

It checks the forecast against real readings and makes an adjustment.

**CLICK 4 · Show the new estimate.**

The new estimate is 10.8 degrees.

**CLICK 5 · Show the hourly weather record.**

ERA5 gives us a weather record for each hour. We match it to the station reading by place and time.

**NEXT → Slide 10.**

## 10. When and where the records come from | 04:54–05:22

We have about 5.8 million hourly records. On the left, the number nearly triples from 2023 to 2024. The last bar goes up to November 2026.

On the right, Europe makes up about 45 percent of all records. That’s the biggest share in our dataset.

**NEXT → Slide 11.**

## 11. How typical PM2.5 varies across Asian sites | 05:22–05:52

These are four groups of sites in Asia in 2025. We compare a typical reading for each group.

The value for the sites in Pakistan is about ten times the value for the sites in Japan. Vietnam and Thailand are in between. Each group has just three to six sites.

**NEXT → Slide 12.**

## 12. Early-year and midsummer PM2.5 in Europe | 05:52–06:22

Now look at the same 75 sites in Europe at two times of year. The typical level was about two and a half times as high in January and February as in July and August.

We see higher levels early in the year at 62 of the 75 sites.

**NEXT → Slide 13.**

## 13. The PM2.5 distribution and its outliers | 06:22–07:01

Finally, let’s look at how often PM2.5 readings are very high. Most readings are in the bars on the left. The orange bars show readings above 54 micrograms per cubic meter. About 6.6 percent of readings were above that line.

The largest number came from one station in August 2025. That station reported more than a hundred readings above 3,000 that month. We’d need to check the station’s records to understand why. Thank you.

**END · Leave Slide 13 on screen.**
