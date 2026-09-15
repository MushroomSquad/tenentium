package wizard

import "github.com/AlecAivazis/survey/v2"

type SurveyPrompter struct{}

func (SurveyPrompter) AskText(prompt string) (string, error) {
	var a string
	return a, survey.AskOne(&survey.Input{Message: prompt}, &a)
}
func (SurveyPrompter) AskString(prompt string, options []string) (string, error) {
	var a string
	return a, survey.AskOne(&survey.Select{Message: prompt, Options: options}, &a)
}
func (SurveyPrompter) AskBool(prompt string) (bool, error) {
	var a bool
	return a, survey.AskOne(&survey.Confirm{Message: prompt}, &a)
}
