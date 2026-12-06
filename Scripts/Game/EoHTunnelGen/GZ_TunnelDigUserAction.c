//! Dig out a tunnel collapse with the entrenching tool in hand. Shown on a GZ_TunnelCollapseComponent that is in its
//! last state; the tool check and the digging animation are those of the vanilla building action
//! (SCR_CampaignBuildingBuildUserAction), without its supplies and building preview.
class GZ_TunnelDigUserAction : SCR_ScriptedUserAction
{
	protected GZ_TunnelCollapseComponent m_Collapse;

	//------------------------------------------------------------------------------------------------
	override void Init(IEntity pOwnerEntity, GenericComponent pManagerComponent)
	{
		m_Collapse = GZ_TunnelCollapseComponent.Cast(pOwnerEntity.FindComponent(GZ_TunnelCollapseComponent));
	}

	//------------------------------------------------------------------------------------------------
	override bool CanBeShownScript(IEntity user)
	{
		return m_Collapse && m_Collapse.CanDig() && super.CanBeShownScript(user);
	}

	//------------------------------------------------------------------------------------------------
	override bool CanBePerformedScript(IEntity user)
	{
		if (GetShovel(user))
			return true;

		SetCannotPerformReason("Entrenching tool in hand needed");
		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected IEntity GetShovel(IEntity user)
	{
		SCR_GadgetManagerComponent gadgets = SCR_GadgetManagerComponent.GetGadgetManager(user);
		if (!gadgets)
			return null;

		SCR_CampaignBuildingGadgetToolComponent tool = SCR_CampaignBuildingGadgetToolComponent.Cast(gadgets.GetHeldGadgetComponent());
		if (!tool || tool.GetMode() != EGadgetMode.IN_HAND)
			return null;

		return gadgets.GetHeldGadget();
	}

	//------------------------------------------------------------------------------------------------
	override void OnActionStart(IEntity pUserEntity)
	{
		super.OnActionStart(pUserEntity);

		ChimeraCharacter character = ChimeraCharacter.Cast(pUserEntity);
		if (!character)
			return;

		CharacterControllerComponent controller = character.GetCharacterController();
		if (!controller)
			return;

		CharacterAnimationComponent animation = controller.GetAnimationComponent();

		ItemUseParameters params = new ItemUseParameters();
		params.SetEntity(GetShovel(pUserEntity));
		params.SetAllowMovementDuringAction(false);
		params.SetKeepInHandAfterSuccess(true);
		params.SetCommandID(animation.BindCommand("CMD_Item_Action"));
		params.SetCommandIntArg(1);
		controller.TryUseItemOverrideParams(params);
	}

	//------------------------------------------------------------------------------------------------
	override void OnActionCanceled(IEntity pOwnerEntity, IEntity pUserEntity)
	{
		StopDigging(pUserEntity);
	}

	//------------------------------------------------------------------------------------------------
	override void OnConfirmed(IEntity pUserEntity)
	{
		StopDigging(pUserEntity);
	}

	//------------------------------------------------------------------------------------------------
	protected void StopDigging(IEntity user)
	{
		ChimeraCharacter character = ChimeraCharacter.Cast(user);
		if (!character)
			return;

		CharacterControllerComponent controller = character.GetCharacterController();
		if (!controller)
			return;

		CharacterCommandHandlerComponent handler = controller.GetAnimationComponent().GetCommandHandler();
		if (handler)
			handler.FinishItemUse(true);
	}

	//------------------------------------------------------------------------------------------------
	override void PerformAction(IEntity pOwnerEntity, IEntity pUserEntity)
	{
		if (m_Collapse)
			m_Collapse.DigOut();
	}
}
