//! Engine fault, measured 2026-12-22: deleting a Building with UndergroundStructure 1 in the World Editor damages the
//! Workbench's memory, and after enough deletes the next Play crashes the Workbench (Straight_4 spawned and deleted 400
//! times, then Play: crash; the same with UndergroundStructure 0: no crash; with our component taken out: crash;
//! spawned 400 times and kept: no crash). Every tunnel, cave, karez and room prefab has that flag.
//! Our tools spawn such pieces as local entities by the hundred: the catalog measures every prefab, the snap and cave
//! tools show a ghost of each entry the cursor passes. They hand them in here instead of deleting them: hidden,
//! untraceable and moved out of the way, and get them back for the same prefab. Local entities are not saved with the
//! world and go with it when it closes.
//! Pieces placed by hand, and the generator's pieces, are world entities and are still deleted the normal way.
class GZ_EditorPark
{
	static const vector PARK_AT = "2048 600 2048";
	protected static const int HIDE = EntityFlags.VISIBLE | EntityFlags.TRACEABLE;

	protected static ref map<ResourceName, ref array<ref GZ_ParkedEntity>> s_mParked;
	protected static BaseWorld s_World;
	protected static int s_iSpawned;
	protected static int s_iReused;
	protected static int s_iParked;

	//------------------------------------------------------------------------------------------------
	//! A parked entity of this prefab, put where params say, or a newly spawned one. params.TransformMode must be WORLD
	static IEntity Take(ResourceName prefab, BaseWorld world, EntitySpawnParams params)
	{
		if (!world)
			return null;

		ForWorld(world);
		array<ref GZ_ParkedEntity> free = s_mParked.Get(prefab);
		while (free && !free.IsEmpty())
		{
			int last = free.Count() - 1;
			GZ_ParkedEntity parked = free[last];
			free.Remove(last);
			IEntity root = parked.m_Root;
			if (!root)
				continue;

			root.SetWorldTransform(params.Transform);
			parked.Restore();
			root.Update();
			s_iReused++;
			return root;
		}

		Resource resource = Resource.Load(prefab);
		ArmaReforgerScripted game = GetGame();
		if (!resource || !resource.IsValid() || !game)
			return null;

		s_iSpawned++;
		return game.SpawnEntityPrefabLocal(resource, world, params);
	}

	//------------------------------------------------------------------------------------------------
	//! Instead of delete: hides the entity and keeps it for the next Take of this prefab
	static void Give(IEntity root, ResourceName prefab)
	{
		if (!root)
			return;

		BaseWorld world = root.GetWorld();
		if (!world || prefab == "")
		{
			delete root;
			return;
		}

		ForWorld(world);
		GZ_ParkedEntity parked = new GZ_ParkedEntity();
		parked.Hide(root, HIDE);
		vector mat[4];
		Math3D.MatrixIdentity4(mat);
		mat[3] = PARK_AT;
		root.SetWorldTransform(mat);
		root.Update();
		array<ref GZ_ParkedEntity> free = s_mParked.Get(prefab);
		if (!free)
		{
			free = {};
			s_mParked.Insert(prefab, free);
		}

		free.Insert(parked);
		s_iParked++;
		if (s_iParked % 200 == 0)
			Print(string.Format("GZ_EditorPark: %1 spawned, %2 reused, %3 handed in (deleting them would damage the Workbench's memory)", s_iSpawned, s_iReused, s_iParked));
	}

	//------------------------------------------------------------------------------------------------
	//! Another world (a world was opened or reloaded): the parked entities went with the old one
	protected static void ForWorld(BaseWorld world)
	{
		if (s_mParked && world == s_World)
			return;

		s_mParked = new map<ResourceName, ref array<ref GZ_ParkedEntity>>();
		s_World = world;
	}
}

//! One parked entity, and the flags of each of its parts from before it was hidden
class GZ_ParkedEntity
{
	IEntity m_Root;
	protected ref array<IEntity> m_aParts = {};
	protected ref array<int> m_aFlags = {};

	//------------------------------------------------------------------------------------------------
	void Hide(IEntity root, int flags)
	{
		m_Root = root;
		Collect(root);
		foreach (IEntity part : m_aParts)
		{
			if (part)
				part.ClearFlags(flags, false);
		}
	}

	//------------------------------------------------------------------------------------------------
	void Restore()
	{
		foreach (int i, IEntity part : m_aParts)
		{
			if (part)
				part.SetFlags(m_aFlags[i], false);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void Collect(IEntity entity)
	{
		m_aParts.Insert(entity);
		m_aFlags.Insert(entity.GetFlags());
		IEntity child = entity.GetChildren();
		while (child)
		{
			Collect(child);
			child = child.GetSibling();
		}
	}
}
