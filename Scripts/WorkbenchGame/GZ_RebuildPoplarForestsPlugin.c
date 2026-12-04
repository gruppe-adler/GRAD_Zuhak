#ifdef WORKBENCH
/*
	Rebuild all poplar forests
	--------------------------
	Generates every GZ_PoplarForestGenerator of the open world again, with the same seed.
	Use it after the generator's default settings have changed.

	Plugins > GZ: Rebuild all poplar forests. One undo step; the world is not saved.
*/
[WorkbenchPluginAttribute(
	name: "GZ: Rebuild all poplar forests",
	description: "Generates all poplar forest generators of the open world again",
	wbModules: {"WorldEditor"},
	awesomeFontCode: 0xF1BB
)]
class GZ_RebuildPoplarForestsPlugin : WorldEditorPlugin
{
	//------------------------------------------------------------------------------------------------
	override void Run()
	{
		WorldEditor worldEditor = Workbench.GetModule(WorldEditor);
		if (!worldEditor)
			return;

		WorldEditorAPI api = worldEditor.GetApi();
		if (!api)
			return;

		// collect first: rebuilding changes the entity list
		array<IEntitySource> forests = {};
		int count = api.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource source = api.GetEditorEntity(i);
			if (source && source.GetClassName() == "GZ_PoplarForestGeneratorEntity")
				forests.Insert(source);
		}

		int done = 0;
		api.BeginEntityAction("Rebuild poplar forests");
		foreach (IEntitySource forest : forests)
		{
			GZ_PoplarForestGeneratorEntity generator = GZ_PoplarForestGeneratorEntity.Cast(api.SourceToEntity(forest));
			if (!generator)
				continue;

			BaseContainerTools.WriteToInstance(generator, forest);
			generator.Rebuild();
			done++;
		}

		api.EndEntityAction();

		PrintFormat("GZ_RebuildPoplar: rebuilt %1 of %2 poplar forests", done, forests.Count(), level: LogLevel.NORMAL);
	}
}
#endif
