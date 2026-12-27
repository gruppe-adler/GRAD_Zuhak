[EntityEditorProps(category: "GameScripted/Generators", description: "Scrub generator: scatters dry-land plants where water collects (gullies, hollows, slope feet), upright and never on steep ground", dynamicBox: true, visible: false)]
class GZ_ScrubGeneratorEntityClass : GZ_RockDebrisGeneratorEntityClass
{
}

//! One plant model of a scrub colony
[BaseContainerProps(namingConvention: NamingConvention.NC_MUST_HAVE_NAME)]
class GZ_ScrubPlant : SmallForestGeneratorClusterObject
{
	[Attribute(defvalue: "1", uiwidget: UIWidgets.SpinBox, desc: "How often this model is picked compared to the others of the colony. Only this counts in a colony, the counts and radii of the object are not used", params: "0 100 0.1")]
	float m_fWeight;

	[Attribute(defvalue: "0", desc: "Another species that grows in between, see Companion Share of the colony")]
	bool m_bCompanion;
}

//! Colonies of one species: an uneven patch, dense in the middle and loose at the edge, with a few plants around it.
//! The densities per hectare count colonies on suitable ground
[BaseContainerProps(namingConvention: NamingConvention.NC_MUST_HAVE_NAME)]
class GZ_ScrubColonyCluster : ForestGeneratorCircleCluster
{
	[Attribute(defvalue: "0", uiwidget: UIWidgets.Slider, desc: "Driest ground the species grows on: 0 = open dry slope, 0.5 = hollow or slope foot, 1 = gully floor or river bank", params: "0 1 0.01")]
	float m_fMoistureFrom;

	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, desc: "Moistest ground the species grows on, same scale", params: "0 1 0.01")]
	float m_fMoistureTo;

	[Attribute(defvalue: "0", uiwidget: UIWidgets.Slider, desc: "How close to a river or canal it has to be: 0 = does not matter, 0.7 = on the bank, 1 = at the water's edge", params: "0 1 0.01")]
	float m_fOpenWater;

	[Attribute(defvalue: "2", uiwidget: UIWidgets.SpinBox, desc: "Radius of the smallest colonies [m]. Small ones are more common than large ones", params: "0.5 50 0.1")]
	float m_fColonyRadiusMin;

	[Attribute(defvalue: "7", uiwidget: UIWidgets.SpinBox, desc: "Radius of the largest colonies [m]", params: "0.5 50 0.1")]
	float m_fColonyRadiusMax;

	[Attribute(defvalue: "0.9", uiwidget: UIWidgets.SpinBox, desc: "Distance between plants in the middle of a colony [m], with Scrub Amount 1", params: "0.2 20 0.05")]
	float m_fSpacing;

	[Attribute(defvalue: "0.12", uiwidget: UIWidgets.Slider, desc: "Share of companion plants in the colony", params: "0 1 0.01")]
	float m_fCompanionShare;
}

//! Scatters scrub the way it grows on dry hills. Before planting, the runoff over the area (and a strip around it) is
//! worked out from the terrain: every square hands its water to its lowest neighbour. Squares that gather much water on
//! gentle ground are moist: gully floors, hollows, the foot of slopes. Slopes facing north dry out more slowly.
//! Rivers and canals of the world make their banks moist as well.
//! - colony clusters (GZ_ScrubColonyCluster) are patches of one species with a few companions, each species on the ground
//!   it likes (dry to moist, or only at open water). A species rules some stretches of land and is missing from others,
//!   two colonies do not share the same spot
//! - clusters: density per hectare as authored counts for moist ground, dry ground only gets the Dry Ground Share
//! - plain circle clusters still work: there, plants with "_dry" in the prefab path are hardy and also grow scattered on
//!   dry ground, all others need moisture
//! - plants get larger with moisture, and stay out of the middle of large stream beds (washed out by floods)
//! - nothing grows on slopes above Max Slope
//! Everything else (shape, clusters, obstacles, regeneration) comes from the rock debris generator, which is unchanged.
class GZ_ScrubGeneratorEntity : GZ_RockDebrisGeneratorEntity
{
	[Attribute(defvalue: "1", uiwidget: UIWidgets.Slider, category: "Scrub", desc: "Amount of scrub: 1 = as authored in the clusters, 2 = twice as many plants per group, 0 = none", params: "0 4 0.05")]
	protected float m_fScrubAmount;

	[Attribute(defvalue: "0.05", uiwidget: UIWidgets.Slider, category: "Scrub", desc: "Dry ground share: how many groups grow on dry ground compared to moist ground. 0 = only where water collects, 1 = everywhere the same", params: "0 1 0.01")]
	protected float m_fDryGroundShare;

	[Attribute(defvalue: "40", uiwidget: UIWidgets.Slider, category: "Scrub", desc: "Max slope [deg] plants can stand on. They thin out over the last 12 degrees below it", params: "5 60 1")]
	protected float m_fMaxPlantSlope;

	[Attribute(defvalue: "0", category: "Debug", desc: "Print how much of the area is moist, how long the runoff took and how many colonies and plants of each species were placed")]
	protected bool m_bPrintWaterStats;

#ifdef WORKBENCH

	protected static const string HARDY_KEYWORD = "_dry";			//!< prefab path part of plants that also grow on dry ground
	protected static const float WATER_CELL_SIZE = 4;				//!< [m] squares of the runoff map
	protected static const int WATER_MAX_CELLS = 250000;			//!< larger areas get larger squares
	protected static const float WATER_MARGIN = 80;					//!< [m] ground around the area that also drains into it
	protected static const float WATER_LOG_DRY = 6.5;				//!< log2(catchment per metre / slope) where ground starts to be moist
	protected static const float WATER_LOG_MOIST = 11;			//!< log2(catchment per metre / slope) of fully moist ground
	protected static const float WATER_MIN_SLOPE = 0.08;			//!< flatter ground counts as this slope (tangent)
	protected static const float WATER_NORTH_BONUS = 0.12;			//!< extra moisture on slopes facing north
	protected static const float STREAM_BED_AREA = 40000;			//!< [m2] catchment from which a stream bed is washed clear
	protected static const float STREAM_BED_KEEP = 0.3;				//!< share of the moisture score left in such a bed
	protected static const float PLANT_SLOPE_SOFTNESS = 12;			//!< [deg] plants thin out over this range below the max slope
	protected static const float HARDY_DRY_CHANCE = 0.6;			//!< chance of a hardy plant on fully dry ground, inside a group
	protected static const float THIRSTY_DRY_CHANCE = 0.06;			//!< chance of any other plant on fully dry ground, inside a group
	protected static const float SCALE_DRY = 0.75;					//!< size factor on dry ground
	protected static const float SCALE_MOIST = 1.15;				//!< size factor on moist ground
	protected static const float BANK_REACH_MIN = 5;				//!< [m] moist strip along the narrowest canal
	protected static const float BANK_REACH_PER_WIDTH = 3;			//!< [m] more per metre of water width
	protected static const float BANK_REACH_MAX = 25;				//!< [m] widest moist strip
	protected static const float BANK_HEIGHT = 1;					//!< [m] ground up to this much above the water is fully moist, 2 m more and it is dry
	protected static const float BANK_DEPTH = 4;					//!< [m] ground further below the water does not belong to it
	protected static const float GROUND_SOFTNESS = 0.12;			//!< a species fades out over this much moisture outside its range
	protected static const float TERRITORY_SIZE = 45;				//!< [m] size of the stretches of land a species rules or is missing from
	protected static const float OUTLIER_SHARE = 0.08;				//!< plants that stand around their colony
	protected static const float OUTLIER_REACH = 1.8;				//!< how far out, in colony radii
	protected static const float COLONY_STRETCH = 1.7;				//!< longest colonies, length to width

	protected ref array<float> m_aMoisture;							//!< 0..1 per square, row by row; only filled while the grid is populated
	protected ref array<float> m_aOpenWater;						//!< same for the nearness of rivers and canals, 1 = at the water
	protected ref array<bool> m_aTaken;								//!< same, squares that already belong to a colony
	protected int m_iWaterCountX;
	protected int m_iWaterCountZ;
	protected float m_fWaterMinX;
	protected float m_fWaterMinZ;
	protected float m_fWaterCell;

	//------------------------------------------------------------------------------------------------
	protected override void PopulateGrid(array<float> polygon2D, array<vector> polygon3D)
	{
		BuildMoistureMap(polygon3D);
		super.PopulateGrid(polygon2D, polygon3D);
		m_aMoisture = null; // frees RAM
		m_aOpenWater = null;
		m_aTaken = null;
	}

	//------------------------------------------------------------------------------------------------
	//! Runoff over the terrain, see the class description. Reads the terrain only, changes nothing
	//! \param[in] polygon3D shape points in local space
	protected void BuildMoistureMap(array<vector> polygon3D)
	{
		m_aMoisture = null;
		m_aOpenWater = null;
		m_aTaken = null;
		if (!polygon3D || polygon3D.IsEmpty())
			return;

		int startTick = System.GetTickCount();

		vector worldMat[4];
		GetWorldTransform(worldMat);
		vector first = polygon3D[0].Multiply4(worldMat);
		float minX = first[0];
		float maxX = first[0];
		float minZ = first[2];
		float maxZ = first[2];
		foreach (vector pointLocal : polygon3D)
		{
			vector pointWorld = pointLocal.Multiply4(worldMat);
			minX = Math.Min(minX, pointWorld[0]);
			maxX = Math.Max(maxX, pointWorld[0]);
			minZ = Math.Min(minZ, pointWorld[2]);
			maxZ = Math.Max(maxZ, pointWorld[2]);
		}

		float sizeX = maxX - minX + 2 * WATER_MARGIN;
		float sizeZ = maxZ - minZ + 2 * WATER_MARGIN;
		m_fWaterMinX = minX - WATER_MARGIN;
		m_fWaterMinZ = minZ - WATER_MARGIN;
		m_fWaterCell = Math.Max(WATER_CELL_SIZE, Math.Sqrt(sizeX * sizeZ / WATER_MAX_CELLS));
		m_iWaterCountX = Math.Ceil(sizeX / m_fWaterCell);
		m_iWaterCountZ = Math.Ceil(sizeZ / m_fWaterCell);

		int countX = m_iWaterCountX;
		int countZ = m_iWaterCountZ;
		int count = countX * countZ;
		BaseWorld world = GetWorld();

		array<float> heights = {};
		heights.Resize(count);
		float quarter = m_fWaterCell * 0.25;
		for (int z = 0; z < countZ; z++)
		{
			for (int x = 0; x < countX; x++)
			{
				float px = m_fWaterMinX + (x + 0.5) * m_fWaterCell;
				float pz = m_fWaterMinZ + (z + 0.5) * m_fWaterCell;
				heights[z * countX + x] = 0.25 * (world.GetSurfaceY(px - quarter, pz - quarter) + world.GetSurfaceY(px + quarter, pz - quarter) + world.GetSurfaceY(px - quarter, pz + quarter) + world.GetSurfaceY(px + quarter, pz + quarter));
			}
		}

		// where each square drains to: its steepest lower neighbour; a small hollow runs over to the nearest lower ground.
		// Water only ever goes to lower ground, so there are no loops
		array<int> receivers = {};
		array<int> sources = {};
		array<float> catchment = {};
		receivers.Resize(count);
		sources.Resize(count);
		catchment.Resize(count);
		for (int i = 0; i < count; i++)
		{
			sources[i] = 0;
			catchment[i] = m_fWaterCell * m_fWaterCell;
		}

		for (int z = 0; z < countZ; z++)
		{
			for (int x = 0; x < countX; x++)
			{
				int receiver = -1;
				for (int ring = 1; ring <= 5 && receiver < 0; ring++)
				{
					receiver = FindLowerSquare(heights, x, z, ring);
				}

				receivers[z * countX + x] = receiver;
				if (receiver >= 0)
					sources[receiver] = sources[receiver] + 1;
			}
		}

		// hand the water down, squares nobody drains into first
		array<int> queue = {};
		queue.Reserve(count);
		for (int i = 0; i < count; i++)
		{
			if (sources[i] == 0)
				queue.Insert(i);
		}

		for (int next = 0; next < queue.Count(); next++)
		{
			int from = queue[next];
			int to = receivers[from];
			if (to < 0)
				continue;

			catchment[to] = catchment[to] + catchment[from];
			sources[to] = sources[to] - 1;
			if (sources[to] == 0)
				queue.Insert(to);
		}

		// moisture score
		array<float> raw = {};
		raw.Resize(count);
		array<float> north = {};
		north.Resize(count);
		for (int z = 0; z < countZ; z++)
		{
			for (int x = 0; x < countX; x++)
			{
				int index = z * countX + x;
				int west = z * countX + Math.Max(x - 1, 0);
				int east = z * countX + Math.Min(x + 1, countX - 1);
				int south = Math.Max(z - 1, 0) * countX + x;
				int northern = Math.Min(z + 1, countZ - 1) * countX + x;
				float gradientX = (heights[east] - heights[west]) / (2 * m_fWaterCell);
				float gradientZ = (heights[northern] - heights[south]) / (2 * m_fWaterCell);
				float slope = Math.Sqrt(gradientX * gradientX + gradientZ * gradientZ);

				float wetness = Math.Log2(catchment[index] / m_fWaterCell / Math.Max(slope, WATER_MIN_SLOPE));
				float score = Math.Clamp((wetness - WATER_LOG_DRY) / (WATER_LOG_MOIST - WATER_LOG_DRY), 0, 1);
				raw[index] = score * score * (3 - 2 * score);
				north[index] = Math.Clamp(-gradientZ / Math.Sqrt(1 + slope * slope) / 0.6, 0, 1); // ground falling towards +Z faces north
			}
		}

		AddOpenWater(heights);
		m_aTaken = {};
		m_aTaken.Resize(count);

		// moisture reaches a little beyond the water line: the banks
		m_aMoisture = {};
		m_aMoisture.Resize(count);
		int moistSquares;
		for (int z = 0; z < countZ; z++)
		{
			for (int x = 0; x < countX; x++)
			{
				float sum;
				for (int dz = -1; dz <= 1; dz++)
				{
					for (int dx = -1; dx <= 1; dx++)
					{
						sum += raw[Math.ClampInt(z + dz, 0, countZ - 1) * countX + Math.ClampInt(x + dx, 0, countX - 1)];
					}
				}

				int index = z * countX + x;
				float moisture = 0.45 * raw[index] + 0.55 * sum / 9 + WATER_NORTH_BONUS * north[index];
				if (catchment[index] > STREAM_BED_AREA)
					moisture = moisture * STREAM_BED_KEEP;

				moisture = Math.Clamp(Math.Max(moisture, m_aOpenWater[index]), 0, 1);
				m_aTaken[index] = false;
				m_aMoisture[index] = moisture;
				if (moisture > 0.5)
					moistSquares++;
			}
		}

		if (m_bPrintWaterStats)
			PrintFormat("Scrub generator: %1 x %2 squares of %3 m, %4 percent moist, %5 ms", countX, countZ, m_fWaterCell, 100.0 * moistSquares / count, System.GetTickCount() - startTick, level: LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	//! Fills m_aOpenWater: 1 at the edge of a river or canal, falling to 0 at the end of its moist strip.
	//! Water in caves and canals high above the ground do not count
	//! \param[in] heights
	protected void AddOpenWater(notnull array<float> heights)
	{
		int count = heights.Count();
		m_aOpenWater = {};
		m_aOpenWater.Resize(count);
		for (int i = 0; i < count; i++)
		{
			m_aOpenWater[i] = 0;
		}

		array<RiverEntity> rivers = {};
		RiverEntity.GetExistingInstances(rivers);
		array<vector> points = {};
		array<float> widths = {};
		BaseWorld world = GetWorld();
		foreach (RiverEntity river : rivers)
		{
			if (!river || river.GetWorld() != world) // GetParent() is null for every river in the editor
				continue;

			if (!river.GetCentralPolyline(points, widths, 0.5))
				continue;

			for (int p = 1, pointCount = points.Count(); p < pointCount; p++)
			{
				AddWaterSegment(heights, points[p - 1], points[p], 0.25 * (widths[p - 1] + widths[p]));
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! \param[in] heights
	//! \param[in] from world position on the water
	//! \param[in] to world position on the water
	//! \param[in] halfWidth of the water
	protected void AddWaterSegment(notnull array<float> heights, vector from, vector to, float halfWidth)
	{
		float reach = Math.Min(BANK_REACH_MIN + BANK_REACH_PER_WIDTH * 2 * halfWidth, BANK_REACH_MAX);
		float range = halfWidth + reach;
		int startX = Math.Floor((Math.Min(from[0], to[0]) - range - m_fWaterMinX) / m_fWaterCell);
		int endX = Math.Floor((Math.Max(from[0], to[0]) + range - m_fWaterMinX) / m_fWaterCell);
		int startZ = Math.Floor((Math.Min(from[2], to[2]) - range - m_fWaterMinZ) / m_fWaterCell);
		int endZ = Math.Floor((Math.Max(from[2], to[2]) + range - m_fWaterMinZ) / m_fWaterCell);
		if (endX < 0 || endZ < 0 || startX >= m_iWaterCountX || startZ >= m_iWaterCountZ)
			return;

		startX = Math.Max(startX, 0);
		startZ = Math.Max(startZ, 0);
		endX = Math.Min(endX, m_iWaterCountX - 1);
		endZ = Math.Min(endZ, m_iWaterCountZ - 1);

		float waterY = 0.5 * (from[1] + to[1]);
		vector flatFrom = Vector(from[0], 0, from[2]);
		vector flatTo = Vector(to[0], 0, to[2]);
		for (int z = startZ; z <= endZ; z++)
		{
			for (int x = startX; x <= endX; x++)
			{
				int index = z * m_iWaterCountX + x;
				float above = heights[index] - waterY;
				if (above < -BANK_DEPTH || above > BANK_HEIGHT + 2)
					continue;

				vector square = Vector(m_fWaterMinX + (x + 0.5) * m_fWaterCell, 0, m_fWaterMinZ + (z + 0.5) * m_fWaterCell);
				float distance = Math3D.PointLineSegmentDistance(square, flatFrom, flatTo) - halfWidth;
				float near = 1 - Math.Clamp(distance / reach, 0, 1);
				near = near * (1 - Math.Clamp((above - BANK_HEIGHT) / 2, 0, 1));
				if (near > m_aOpenWater[index])
					m_aOpenWater[index] = near;
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Steepest way down from a square to the squares on a ring around it
	//! \param[in] heights
	//! \param[in] x
	//! \param[in] z
	//! \param[in] ring distance of the ring in squares
	//! \return index of the lower square, -1 if all of them are higher
	protected int FindLowerSquare(notnull array<float> heights, int x, int z, int ring)
	{
		float height = heights[z * m_iWaterCountX + x];
		float steepest = 0;
		int result = -1;
		for (int dz = -ring; dz <= ring; dz++)
		{
			int squareZ = z + dz;
			if (squareZ < 0 || squareZ >= m_iWaterCountZ)
				continue;

			int step = 1;
			if (dz != -ring && dz != ring) // only the two ends of the rows in between belong to the ring
				step = 2 * ring;

			for (int dx = -ring; dx <= ring; dx += step)
			{
				int squareX = x + dx;
				if (squareX < 0 || squareX >= m_iWaterCountX)
					continue;

				float drop = (height - heights[squareZ * m_iWaterCountX + squareX]) / Math.Sqrt(dx * dx + dz * dz);
				if (drop > steepest)
				{
					steepest = drop;
					result = squareZ * m_iWaterCountX + squareX;
				}
			}
		}

		return result;
	}

	//------------------------------------------------------------------------------------------------
	//! \param[in] pointWorld
	//! \return moisture 0..1 at a world position
	protected float GetMoisture(vector pointWorld)
	{
		int index = GetSquare(pointWorld);
		if (index < 0)
			return 0;

		return m_aMoisture[index];
	}

	//------------------------------------------------------------------------------------------------
	//! \param[in] pointWorld
	//! \return index of the square at a world position, -1 outside the map or without a map
	protected int GetSquare(vector pointWorld)
	{
		if (!m_aMoisture || m_aMoisture.IsEmpty())
			return -1;

		int x = Math.Floor((pointWorld[0] - m_fWaterMinX) / m_fWaterCell);
		int z = Math.Floor((pointWorld[2] - m_fWaterMinZ) / m_fWaterCell);
		if (x < 0 || z < 0 || x >= m_iWaterCountX || z >= m_iWaterCountZ)
			return -1;

		return z * m_iWaterCountX + x;
	}

	//------------------------------------------------------------------------------------------------
	//! \param[in] colony
	//! \param[in] square see GetSquare
	//! \return 0..1: how well the ground of a square suits a species
	protected float GetGroundFit(notnull GZ_ScrubColonyCluster colony, int square)
	{
		float moisture;
		float openWater;
		if (square >= 0)
		{
			moisture = m_aMoisture[square];
			openWater = m_aOpenWater[square];
		}

		float fit = 1;
		if (colony.m_fMoistureFrom > 0)
			fit = Math.Clamp((moisture - colony.m_fMoistureFrom) / GROUND_SOFTNESS + 1, 0, 1);

		if (colony.m_fMoistureTo < 1)
			fit = fit * Math.Clamp((colony.m_fMoistureTo - moisture) / GROUND_SOFTNESS + 1, 0, 1);

		if (colony.m_fOpenWater > 0)
			fit = fit * Math.Clamp((openWater - colony.m_fOpenWater) / GROUND_SOFTNESS + 1, 0, 1);

		return fit;
	}

	//------------------------------------------------------------------------------------------------
	//! \param[in] pointWorld
	//! \return 0..1: 1 on gentle ground, 0 from Max Slope on
	protected float GetPlantSlopeChance(vector pointWorld)
	{
		vector normal = GetGroundNormal(pointWorld);
		float slopeDeg = Math.Acos(Math.Clamp(normal[1], -1, 1)) * Math.RAD2DEG;
		return Math.Clamp((m_fMaxPlantSlope - slopeDeg) / PLANT_SLOPE_SOFTNESS, 0, 1);
	}

	//------------------------------------------------------------------------------------------------
	protected override void GenerateCircleCluster(notnull ForestGeneratorCircleCluster cluster, notnull array<float> polygon2D, notnull SCR_AABB bbox)
	{
		GZ_ScrubColonyCluster colony = GZ_ScrubColonyCluster.Cast(cluster);
		if (colony)
			GenerateColonies(colony, polygon2D, bbox);
		else
			super.GenerateCircleCluster(cluster, polygon2D, bbox);
	}

	//------------------------------------------------------------------------------------------------
	//! All colonies of one species
	protected void GenerateColonies(notnull GZ_ScrubColonyCluster colony, notnull array<float> polygon2D, notnull SCR_AABB bbox)
	{
		float amount = m_fRockAmount * m_fScrubAmount;
		if (amount <= 0)
			return;

		array<GZ_ScrubPlant> species = {};
		array<GZ_ScrubPlant> companions = {};
		foreach (SmallForestGeneratorClusterObject clusterObject : colony.m_aObjects)
		{
			GZ_ScrubPlant plant = GZ_ScrubPlant.Cast(clusterObject);
			if (!plant || plant.m_fWeight <= 0 || plant.m_Prefab.IsEmpty())
				continue;

			if (plant.m_bCompanion)
				companions.Insert(plant);
			else
				species.Insert(plant);
		}

		if (species.IsEmpty())
			return;

		vector worldMat[4];
		GetWorldTransform(worldMat);
		int noiseSeed = 100 + 10 * m_aClusters.Find(colony);
		float density = SafeRandomFloatInclusive(colony.m_fMinCDENSHA, colony.m_fMaxCDENSHA);
		int colonies;
		int plants;
		for (int c, tries = Math.Ceil(m_fArea * HECTARE_CONVERSION_FACTOR * density); c < tries; c++)
		{
			vector centre;
			if (!GetClusterPoint(polygon2D, bbox, centre, 0, colony.m_iPlacementArea != 2, colony.m_iPlacementArea != 1))
				continue;

			vector centreWorld = centre.Multiply4(worldMat);
			int square = GetSquare(centreWorld);
			if (square < 0 || m_aTaken[square])
				continue;

			float chance = GetGroundFit(colony, square) * Math.Lerp(m_fDryGroundShare, 1, m_aMoisture[square]);
			chance = chance * Math.Clamp((PatchNoise(centreWorld[0], centreWorld[2], TERRITORY_SIZE, noiseSeed) - 0.3) / 0.3, 0, 1);
			if (m_RandomGenerator.RandFloat01() >= chance || GetPlantSlopeChance(centreWorld) <= 0)
				continue;

			float share = m_RandomGenerator.RandFloat01();
			float radius = Math.Lerp(colony.m_fColonyRadiusMin, colony.m_fColonyRadiusMax, share * share); // many small ones, few large ones
			int placed = GenerateColony(colony, species, companions, centre, radius, amount, polygon2D, noiseSeed + 1);
			if (placed == 0)
				continue;

			TakeSquares(centreWorld, 0.7 * radius);
			colonies++;
			plants += placed;
		}

		if (m_bPrintWaterStats)
		{
			string prefabPath = species[0].m_Prefab;
			PrintFormat("Scrub generator: %1 colonies, %2 plants of %3", colonies, plants, FilePath.StripPath(prefabPath), level: LogLevel.NORMAL);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! One colony
	//! \return number of plants placed
	protected int GenerateColony(notnull GZ_ScrubColonyCluster colony, notnull array<GZ_ScrubPlant> species, notnull array<GZ_ScrubPlant> companions, vector centre, float radius, float amount, notnull array<float> polygon2D, int noiseSeed)
	{
		vector worldMat[4];
		GetWorldTransform(worldMat);

		float stretch = Math.Sqrt(m_RandomGenerator.RandFloatXY(1, COLONY_STRETCH));
		vector along = vector.FromYaw(m_RandomGenerator.RandFloatXY(0, 360));
		vector across = Vector(along[2], 0, -along[0]);
		float edgeSize = Math.Max(0.8 * radius, 1.2);
		float spacing = Math.Max(colony.m_fSpacing, 0.2);
		float wanted = Math.PI * radius * radius / (spacing * spacing) * amount;
		int tries = Math.Floor(wanted);
		if (m_RandomGenerator.RandFloat01() < wanted - tries)
			tries++;

		tries = Math.Max(tries, 1);
		int placed;
		for (int i = 0; i < tries; i++)
		{
			// even over the ellipse; a few stand outside
			bool outlier = m_RandomGenerator.RandFloat01() < OUTLIER_SHARE;
			float out01 = Math.Sqrt(m_RandomGenerator.RandFloat01());
			if (outlier)
				out01 = m_RandomGenerator.RandFloatXY(1, OUTLIER_REACH);

			float angle = m_RandomGenerator.RandFloatXY(0, Math.PI2);
			vector pointLocal = centre + along * (Math.Cos(angle) * out01 * radius * stretch) + across * (Math.Sin(angle) * out01 * radius / stretch);
			if (!Math2D.IsPointInPolygon(polygon2D, pointLocal[0], pointLocal[2]))
				continue;

			vector pointWorld = pointLocal.Multiply4(worldMat);
			if (!outlier)
			{
				// uneven outline, thinning out towards it
				out01 = out01 / Math.Lerp(0.55, 1.25, PatchNoise(pointWorld[0], pointWorld[2], edgeSize, noiseSeed));
				if (out01 >= 1)
					continue;

				float thin = Math.Clamp((out01 - 0.4) / 0.6, 0, 1);
				if (m_RandomGenerator.RandFloat01() < thin * thin)
					continue;
			}

			m_iStatsTested++;
			float slopeChance = GetPlantSlopeChance(pointWorld);
			if (slopeChance <= 0)
			{
				m_iStatsRejectedPhysical++;
				continue;
			}

			int square = GetSquare(pointWorld);
			if (m_RandomGenerator.RandFloat01() >= slopeChance * GetGroundFit(colony, square))
			{
				m_iStatsRejectedProbability++;
				continue;
			}

			GZ_ScrubPlant source;
			if (!companions.IsEmpty() && m_RandomGenerator.RandFloat01() < colony.m_fCompanionShare)
				source = PickPlant(companions);
			else
				source = PickPlant(species);

			GZ_ScrubPlant plant = GZ_ScrubPlant.Cast(source.Clone());
			if (!plant)
				continue;

			m_aGridEntries.Insert(plant);
			SetObjectScale(plant);
			if (m_Grid.IsColliding(pointWorld, plant))
				continue;

			// old large plants in the middle, young ones outside; taller where there is more water
			plant.m_fScale = plant.m_fScale * Math.Lerp(1.12, 0.72, Math.Clamp(out01, 0, 1)) * Math.Lerp(0.92, 1.1, GetMoisture(pointWorld));
			plant.m_eType = SCR_ETreeType.CLUSTER;
			m_Grid.AddEntry(plant, pointWorld);
			placed++;
		}

		return placed;
	}

	//------------------------------------------------------------------------------------------------
	//! \param[in] plants not empty
	//! \return one of them, by weight
	protected GZ_ScrubPlant PickPlant(notnull array<GZ_ScrubPlant> plants)
	{
		float sum;
		foreach (GZ_ScrubPlant candidate : plants)
		{
			sum += candidate.m_fWeight;
		}

		float pick = m_RandomGenerator.RandFloat01() * sum;
		foreach (GZ_ScrubPlant candidate : plants)
		{
			pick -= candidate.m_fWeight;
			if (pick < 0)
				return candidate;
		}

		return plants[plants.Count() - 1];
	}

	//------------------------------------------------------------------------------------------------
	//! Marks the squares of a colony, so that no other one starts there
	protected void TakeSquares(vector centreWorld, float radius)
	{
		int reach = Math.Ceil(radius / m_fWaterCell);
		int centreX = Math.Floor((centreWorld[0] - m_fWaterMinX) / m_fWaterCell);
		int centreZ = Math.Floor((centreWorld[2] - m_fWaterMinZ) / m_fWaterCell);
		for (int z = Math.Max(centreZ - reach, 0); z <= centreZ + reach && z < m_iWaterCountZ; z++)
		{
			for (int x = Math.Max(centreX - reach, 0); x <= centreX + reach && x < m_iWaterCountX; x++)
			{
				float dx = m_fWaterMinX + (x + 0.5) * m_fWaterCell - centreWorld[0];
				float dz = m_fWaterMinZ + (z + 0.5) * m_fWaterCell - centreWorld[2];
				if (dx * dx + dz * dz <= radius * radius || (x == centreX && z == centreZ))
					m_aTaken[z * m_iWaterCountX + x] = true;
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! One random centre, kept or dropped by moisture. Unlike the rocks, dropped groups are not placed elsewhere:
	//! an area without gullies stays nearly bare
	protected override bool GetBiasedClusterPoint(notnull array<float> polygon2D, notnull SCR_AABB bbox, out vector clusterCenter, float additionalDistance, bool allowInForest, bool allowInOutline)
	{
		m_fClusterBoost = m_fScrubAmount;
		if (m_fScrubAmount <= 0)
			return false;

		if (!GetClusterPoint(polygon2D, bbox, clusterCenter, additionalDistance, allowInForest, allowInOutline))
			return false;

		vector worldMat[4];
		GetWorldTransform(worldMat);
		vector worldCentre = clusterCenter.Multiply4(worldMat);

		float keep = Math.Lerp(m_fDryGroundShare, 1, GetMoisture(worldCentre));
		keep = keep * Math.Lerp(ZONE_NOISE_FLOOR, 1, PatchNoise(worldCentre[0], worldCentre[2], ZONE_NOISE_SIZE, 11)); // loose patches, no even rows
		return m_RandomGenerator.RandFloat01() < keep;
	}

	//------------------------------------------------------------------------------------------------
	//! Slope and moisture at the plant itself (scale is already set)
	//! \return false if the plant must not be spawned
	protected override bool ApplyTerrainRules(notnull SCR_ForestGeneratorTreeBase object, vector pointWorld)
	{
		vector normal = GetGroundNormal(pointWorld);
		float slopeDeg = Math.Acos(Math.Clamp(normal[1], -1, 1)) * Math.RAD2DEG;
		m_iStatsTested++;
		if (slopeDeg >= m_fMaxPlantSlope)
		{
			m_iStatsRejectedPhysical++;
			return false;
		}

		float moisture = GetMoisture(pointWorld);
		float dryChance = THIRSTY_DRY_CHANCE;
		string prefabPath = object.m_Prefab;
		if (prefabPath.Contains(HARDY_KEYWORD))
			dryChance = HARDY_DRY_CHANCE;

		float chance = Math.Lerp(dryChance, 1, moisture) * Math.Clamp((m_fMaxPlantSlope - slopeDeg) / PLANT_SLOPE_SOFTNESS, 0, 1);
		if (m_RandomGenerator.RandFloat01() >= chance)
		{
			m_iStatsRejectedProbability++;
			return false;
		}

		object.m_fScale = object.m_fScale * Math.Lerp(SCALE_DRY, SCALE_MOIST, moisture);
		return true;
	}

#endif
}
