import * as SecureStore from 'expo-secure-store';
import {AppState, Linking} from 'react-native';
export function start(navigation, core) {
  const link = Linking.addEventListener('url', ({url}) => {
    if (url === 'field://inbox') navigation.navigate('Inbox');
  });
  const life = AppState.addEventListener('change', async state => {
    if (state === 'active') await core.resume(await SecureStore.getItemAsync('session'));
  });
  return () => { link.remove(); life.remove(); };
}
