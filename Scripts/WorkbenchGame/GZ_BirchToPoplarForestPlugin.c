#ifdef WORKBENCH
/*
	Birch forests to poplars
	------------------------
	Replaces every FG_Forest_Birch / FG_Forest_Birch2 forest generator of the open world with a
	GZ_PoplarForestGenerator on the same shape and with the same obstacle settings.

	Plugins > GZ: Birch forests to poplars. One undo step brings the birches back; the world is not saved.
	Pioneer (brushland) birch generators and birch treelines are left alone.
*/
[WorkbenchPluginAttribute(
	name: "GZ: Birch forests to poplars",
	description: "Replaces all birch forest generators with the poplar forest generator",
	wbModules: {"WorldEditor"},
	awesomeFontCode: 0xF1BB
)]
class GZ_BirchToPoplarForestPlugin : WorldEditorPlugin
{
	[Attribute(defvalue: "0.3", uiwidget: UIWidgets.Slider, desc: "Hazel bushes per tree in the new forests (the birch forests had about 0.3)", params: "0 2 0.05")]
	protected float m_fBushesPerTree;

	protected static const ResourceName GENERATOR = "{6B1C4E2A9D7F3501}Prefabs/Generators/GZ_PoplarForestGenerator.et";

	//------------------------------------------------------------------------------------------------
	override void Run()
	{
		WorldEditorAPI api = Api();
		if (!api)
			return;

		array<IEntitySource> forests = {};
		FindBirchForests(api, forests);
		if (forests.IsEmpty())
		{
			Workbench.Dialog("Birch forests to poplars", "No birch forest generators found in the open world.");
			return;
		}

		string text = string.Format("%1 birch forest generators found. Replace all of them with poplar forests?\nUndo brings them back. The world is not saved.", forests.Count());
		Workbench.ScriptDialog("Birch forests to poplars", text, this);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Replace", true)]
	protected void ButtonReplace()
	{
		WorldEditorAPI api = Api();
		if (!api)
			return;

		array<IEntitySource> forests = {};
		FindBirchForests(api, forests);

		// the obstacle settings both generators share
		array<string> flags = { "m_bAvoidObjects", "m_bAvoidRoads", "m_bAvoidRivers", "m_bAvoidPowerLines", "m_bAvoidTracks", "m_bAvoidLakes", "m_bRegenerateByObstacleChanges" };

		int done = 0;
		api.BeginEntityAction("Birch forests to poplars");
		GZ_PoplarForestGeneratorEntity.s_bHold = true; // generate once, after the settings are in

		foreach (IEntitySource forest : forests)
		{
			IEntitySource shape = forest.GetParent();
			if (!shape)
				continue;

			int layer = forest.GetLayerID();
			array<bool> values = {};
			foreach (string flag : flags)
			{
				bool value = false;
				forest.Get(flag, value);
				values.Insert(value);
			}

			array<IEntitySource> children = {};
			for (int c = forest.GetNumChildren() - 1; c >= 0; c--)
			{
				children.Insert(forest.GetChild(c));
			}

			if (!children.IsEmpty())
				api.DeleteEntities(children);

			api.DeleteEntity(forest);

			IEntitySource created = api.CreateEntity(GENERATOR, string.Empty, layer, shape, vector.Zero, vector.Zero);
			if (!created)
			{
				Print("GZ_BirchToPoplar: could not create the poplar generator - is its prefab registered?", LogLevel.ERROR);
				break;
			}

			foreach (int f, string name : flags)
			{
				if (values[f])
					api.SetVariableValue(created, null, name, "1");
			}

			api.SetVariableValue(created, null, "m_fBushesPerTree", m_fBushesPerTree.ToString());

			GZ_PoplarForestGeneratorEntity generator = GZ_PoplarForestGeneratorEntity.Cast(api.SourceToEntity(created));
			if (generator)
			{
				BaseContainerTools.WriteToInstance(generator, created);
				generator.Regenerate();
			}

			done++;
		}

		GZ_PoplarForestGeneratorEntity.s_bHold = false;
		api.EndEntityAction();

		PrintFormat("GZ_BirchToPoplar: replaced %1 of %2 birch forests", done, forests.Count(), level: LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Cancel")]
	protected void ButtonCancel()
	{
	}

	//------------------------------------------------------------------------------------------------
	protected WorldEditorAPI Api()
	{
		WorldEditor worldEditor = Workbench.GetModule(WorldEditor);
		if (!worldEditor)
			return null;

		return worldEditor.GetApi();
	}

	//------------------------------------------------------------------------------------------------
	protected void FindBirchForests(WorldEditorAPI api, notnull array<IEntitySource> result)
	{
		int count = api.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource source = api.GetEditorEntity(i);
			if (source && source.GetClassName() == "ForestGeneratorEntity" && IsBirchForest(source))
				result.Insert(source);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! true if the generator comes from one of the two birch forest prefabs (or a copy with the same file name)
	protected bool IsBirchForest(IEntitySource source)
	{
		BaseContainer container = source;
		while (container)
		{
			string name = container.GetResourceName();
			if (name.Contains("/FG_Forest_Birch.et") || name.Contains("/FG_Forest_Birch2.et"))
				return true;

			container = container.GetAncestor();
		}

		return false;
	}
}
#endif
