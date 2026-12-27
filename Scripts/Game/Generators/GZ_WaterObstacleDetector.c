#ifdef WORKBENCH

//! Obstacle detector that knows how wide a river really is.
//! The game's own one keeps plants a fixed distance (the river's 'Clearance') off the middle of the river, however wide the
//! water is: at 2.5 m, or at none where it was never set, trees end up standing in it. This one also looks at the water
//! itself: a spot counts as taken where the ground lies under the river's surface, or just above it.
//! Usage: SetAvoidWater(true), then RefreshObstaclesByAABB() as usual.
class GZ_WaterObstacleDetector : SCR_ObstacleDetector
{
	protected static const float CELL = 16;				//!< [m]
	protected static const float WATER_OFFSET = 0.139;	//!< [m] the game draws river water this far above its line
	protected static const float DRY_EDGE = 0.12;		//!< [m] the ground has to be this far above the water
	protected static const float BELOW_GROUND = 3;		//!< [m] water higher than this above the ground is an aqueduct

	protected bool m_bAvoidWater;
	protected ref array<vector> m_aFrom;
	protected ref array<vector> m_aTo;
	protected ref array<float> m_aHalfWidth;
	protected ref map<int, ref array<int>> m_mCells;	//!< pieces of river near each square of CELL metres

	//------------------------------------------------------------------------------------------------
	void SetAvoidWater(bool avoidWater)
	{
		m_bAvoidWater = avoidWater;
	}

	//------------------------------------------------------------------------------------------------
	//! \param[in] min lowest corner of the area that will be asked about
	//! \param[in] max highest corner
	void ReadWater(BaseWorld world, vector min, vector max)
	{
		m_aFrom = {};
		m_aTo = {};
		m_aHalfWidth = {};
		m_mCells = new map<int, ref array<int>>();
		if (!m_bAvoidWater || !world)
			return;

		array<RiverEntity> rivers = {};
		RiverEntity.GetExistingInstances(rivers);
		array<vector> points = {};
		array<float> widths = {};
		foreach (RiverEntity river : rivers)
		{
			if (!river || river.GetWorld() != world || !river.GetCentralPolyline(points, widths, 0.25))
				continue;

			for (int i = 1, count = points.Count(); i < count; i++)
			{
				AddPiece(points[i - 1], points[i], 0.25 * (widths[i - 1] + widths[i]), min, max);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void AddPiece(vector from, vector to, float halfWidth, vector min, vector max)
	{
		float minX = Math.Min(from[0], to[0]) - halfWidth;
		float maxX = Math.Max(from[0], to[0]) + halfWidth;
		float minZ = Math.Min(from[2], to[2]) - halfWidth;
		float maxZ = Math.Max(from[2], to[2]) + halfWidth;
		if (maxX < min[0] || minX > max[0] || maxZ < min[2] || minZ > max[2])
			return;

		int index = m_aFrom.Insert(from);
		m_aTo.Insert(to);
		m_aHalfWidth.Insert(halfWidth);
		for (int x = Math.Floor(minX / CELL), endX = Math.Floor(maxX / CELL); x <= endX; x++)
		{
			for (int z = Math.Floor(minZ / CELL), endZ = Math.Floor(maxZ / CELL); z <= endZ; z++)
			{
				array<int> pieces = m_mCells.Get(Key(x, z));
				if (!pieces)
				{
					pieces = {};
					m_mCells.Set(Key(x, z), pieces);
				}

				pieces.Insert(index);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected int Key(int x, int z)
	{
		return x * 65536 + z;
	}

	//------------------------------------------------------------------------------------------------
	//! \return true where the ground at this place is under water or as good as
	bool IsWet(vector worldPos)
	{
		if (!m_bAvoidWater || !m_mCells)
			return false;

		array<int> pieces = m_mCells.Get(Key(Math.Floor(worldPos[0] / CELL), Math.Floor(worldPos[2] / CELL)));
		if (!pieces)
			return false;

		WorldEditorAPI api = ((WorldEditor)Workbench.GetModule(WorldEditor)).GetApi();
		if (!api || !api.GetWorld())
			return false;

		float ground = api.GetWorld().GetSurfaceY(worldPos[0], worldPos[2]);
		foreach (int index : pieces)
		{
			vector from = m_aFrom[index];
			vector part = m_aTo[index] - from;
			vector away = worldPos - from;
			float rise = part[1];
			part[1] = 0;
			away[1] = 0;
			float squared = part.LengthSq();
			float share = 0;
			if (squared > 0.0001)
				share = Math.Clamp(vector.Dot(part, away) / squared, 0, 1);

			vector miss = away - part * share;
			if (miss.Length() > m_aHalfWidth[index])
				continue;

			float above = from[1] + rise * share + WATER_OFFSET - ground;
			if (above > -DRY_EDGE && above < BELOW_GROUND)
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	override bool HasObstacle(vector worldPos, array<IEntity> exclusionList = null)
	{
		return IsWet(worldPos) || super.HasObstacle(worldPos, exclusionList);
	}

	//------------------------------------------------------------------------------------------------
	override void ClearObstacles()
	{
		super.ClearObstacles();
		m_aFrom = null;
		m_aTo = null;
		m_aHalfWidth = null;
		m_mCells = null;
	}
}

#endif // WORKBENCH
