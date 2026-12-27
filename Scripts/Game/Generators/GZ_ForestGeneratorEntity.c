[EntityEditorProps(category: "GameScripted/Generators", description: "Vanilla forest generator that keeps obstacles in view when several generators share one shape (see Prefabs/Generators/Forest/GZ_FG_*)", dynamicBox: true, visible: false)]
class GZ_ForestGeneratorEntityClass : ForestGeneratorEntityClass
{
}

//! The vanilla ForestGeneratorEntity with three repairs for shapes that carry several generators one after the other:
//! 1. the obstacle query covers the whole shape (plus a margin) and not only the generator's own world bounds;
//! 2. every generator remembers the shape's points from before an edit itself. Vanilla keeps them in one static array that the
//!    first generator of the shape empties, so the next ones log "No previous points ... this edit does not do anything" and skip
//!    their partial regeneration.
//! 3. nothing is planted in river water (Avoid Water; off for reeds).
//! Everything else (trees, clusters, seeds) is the vanilla code.
class GZ_ForestGeneratorEntity : ForestGeneratorEntity
{
	[Attribute(defvalue: "1", desc: "Keep out of the water: nothing is planted where the ground lies under a river, however wide it is. (Avoid Rivers only keeps the river's Clearance from its middle line)", category: "Obstacles")]
	protected bool m_bAvoidWater;

#ifdef WORKBENCH

	protected static const float GZ_OBSTACLE_MARGIN = 100.0;	//!< metres round the shape's anchor points (spline curves bulge, road clearance reaches in)
	protected static const float GZ_OBSTACLE_HEIGHT = 200.0;

	protected ref array<float> m_aGZPreviousPoints2D;

	//------------------------------------------------------------------------------------------------
	//! Obstacles over the shape's own extent
	protected override void RefreshObstacles()
	{
		if (!m_ParentShapeSource)
			return;

		array<vector> points = GetWorldAnchorPoints(m_ParentShapeSource);
		if (!points || points.IsEmpty())
		{
			super.RefreshObstacles();
			return;
		}

		vector mins = points[0];
		vector maxs = points[0];
		foreach (vector point : points)
		{
			for (int axis = 0; axis < 3; axis++)
			{
				if (point[axis] < mins[axis])
					mins[axis] = point[axis];

				if (point[axis] > maxs[axis])
					maxs[axis] = point[axis];
			}
		}

		// what the vanilla query would have covered stays covered
		vector ownMins, ownMaxs;
		GetWorldBounds(ownMins, ownMaxs);
		for (int axis2 = 0; axis2 < 3; axis2++)
		{
			if (ownMins[axis2] < mins[axis2])
				mins[axis2] = ownMins[axis2];

			if (ownMaxs[axis2] > maxs[axis2])
				maxs[axis2] = ownMaxs[axis2];
		}

		mins[0] = mins[0] - GZ_OBSTACLE_MARGIN;
		mins[2] = mins[2] - GZ_OBSTACLE_MARGIN;
		maxs[0] = maxs[0] + GZ_OBSTACLE_MARGIN;
		maxs[2] = maxs[2] + GZ_OBSTACLE_MARGIN;
		mins[1] = mins[1] - GZ_OBSTACLE_HEIGHT * 0.5;
		maxs[1] = maxs[1] + GZ_OBSTACLE_HEIGHT * 0.5;

		GZ_WaterObstacleDetector detector = new GZ_WaterObstacleDetector();
		detector.SetAvoidWater(m_bAvoidWater);
		detector.ReadWater(GetWorld(), mins, maxs);
		s_ObstacleDetector = detector;
		SetAvoidOptions();
		s_ObstacleDetector.RefreshObstaclesByAABB(mins, maxs);
	}

	//------------------------------------------------------------------------------------------------
	//! The detector is shared with the game's own generators: they get theirs back
	protected override void ClearObstacles()
	{
		super.ClearObstacles();
		s_ObstacleDetector = new SCR_ObstacleDetector();
	}

	//------------------------------------------------------------------------------------------------
	//! The shape's points before this edit, kept per generator
	protected override void OnPointChangedInternal(IEntitySource shapeEntitySrc, ShapeEntity shapeEntity, PointChangedSituation situation, int pointIndex, vector position)
	{
		super.OnPointChangedInternal(shapeEntitySrc, shapeEntity, situation, pointIndex, position);

		if (m_aGZPreviousPoints2D || !m_ParentShapeSource)
			return;

		array<vector> points3D = GetAnchorPoints(m_ParentShapeSource);
		m_aGZPreviousPoints2D = {};
		SCR_Math2D.Get2DPolygon(points3D, m_aGZPreviousPoints2D);
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnShapeChangedInternal(IEntitySource shapeEntitySrc, ShapeEntity shapeEntity, array<vector> mins, array<vector> maxes)
	{
		// the vanilla static is empty here for every generator but the first of the shape
		if (m_aGZPreviousPoints2D)
			s_aPreviousPoints2D = m_aGZPreviousPoints2D;

		m_aGZPreviousPoints2D = null;
		super.OnShapeChangedInternal(shapeEntitySrc, shapeEntity, mins, maxes);
	}

#endif // WORKBENCH
}
